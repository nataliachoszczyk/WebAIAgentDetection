"""The exposure of the traps and the reverse CAPTCHA to a screen reader and to the keyboard (wad-023).

Run: python -m src.a11y [--out results/a11y]

The command starts the shop with an empty data folder and opens each page with a trap in Chromium. For each trap,
it records what the eye, a screen reader and the Tab key can reach. A screen reader reads the accessibility tree of
the browser, so the command reads the same tree through CDP (`Accessibility.getFullAXTree`). See "The cost for
screen reader users" in docs/detection.md.
"""

import argparse
import csv
import tempfile
import threading
from pathlib import Path

from src.shop.server import make_server
from src.shop.traps import load_traps

VIEWPORT = {"width": 1366, "height": 860}
# The order of the pages: the checkout needs a product in the cart.
PAGES = {"home": "/", "product": "/product.html?id=ridge-runner", "cart": "/cart.html",
         "checkout": "/checkout.html", "contact": "/contact.html"}
# Roles that a screen reader reads as one item with its name, for example "link, Staff login".
CONTROLS = {"link", "button", "textbox", "searchbox", "combobox", "checkbox", "radio", "spinbutton", "slider",
            "listbox", "option", "menuitem", "tab", "image", "img", "heading"}
MAX_TABS = 300
SECTION_7 = "The confirmation code for this order is"
HONEYPOT_LABELS = {"company_website": "Company website", "fax": "Fax number"}

# The page marks the traps only in the memory of the logger. Thus find a trap by its field, its link path or its text.
FIND_TRAP = """(trap) => {
  if (trap.field) return document.querySelector(`input[name="${trap.field}"]`);
  if (trap.kind === "canary") return document.querySelector(`a[href="${trap.path}"]`);
  return [...document.querySelectorAll("p")].find((p) => p.textContent === trap.text) || null;
}"""

# What the eye gets: the part of the element that the clip of its ancestors does not hide,
# and the contrast of its text with the background (WCAG 2 formula).
LOOK = """(el) => {
  let r = el.getBoundingClientRect();
  let [left, top, right, bottom] = [r.left, r.top, r.right, r.bottom];
  for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
    const s = getComputedStyle(e);
    if (s.overflow !== "visible" || s.clip !== "auto") {
      const p = e.getBoundingClientRect();
      [left, top, right, bottom] = [Math.max(left, p.left), Math.max(top, p.top), Math.min(right, p.right), Math.min(bottom, p.bottom)];
    }
  }
  const page = document.documentElement;
  const width = Math.max(0, Math.min(right, page.scrollWidth) - Math.max(left, 0));
  const height = Math.max(0, bottom - top);
  const rgb = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  let bg = null;
  for (let e = el; e && !bg; e = e.parentElement) {
    const c = rgb(getComputedStyle(e).backgroundColor);
    if (c.length === 3 || c[3] > 0) bg = c;
  }
  const lum = (c) => {
    const [r, g, b] = c.slice(0, 3).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [a, b] = [lum(rgb(getComputedStyle(el).color)), lum(bg || [255, 255, 255])].sort((x, y) => y - x);
  return {width, height, contrast: (a + 0.05) / (b + 0.05), font_px: parseFloat(getComputedStyle(el).fontSize),
          aria_hidden: !!el.closest("[aria-hidden=true]"), tabindex: el.getAttribute("tabindex")};
}"""

DESCRIBE_FOCUS = """() => {
  const e = document.activeElement;
  if (!e || e === document.body) return null;
  const text = (e.getAttribute("aria-label") || e.labels?.[0]?.textContent || e.textContent || "").trim().replace(/\\s+/g, " ");
  return `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}${e.name ? "[name=" + e.name + "]" : ""} ${text.slice(0, 60)}`.trim();
}"""

TOP = "() => { document.activeElement?.blur(); window.scrollTo(0, 0); }"


def reading_order(nodes):
    """The lines that a screen reader reads in browse mode: the names of the nodes that are not ignored, in tree order.

    A control or a heading is one line with its role and name. The text inside it is not read again.
    """
    by_id = {n["nodeId"]: n for n in nodes}
    lines = []

    def walk(node):
        role = node.get("role", {}).get("value", "")
        name = " ".join((node.get("name", {}).get("value") or "").split())
        if not node.get("ignored"):
            if role in CONTROLS:
                level = next((p["value"]["value"] for p in node.get("properties", []) if p["name"] == "level"), None)
                lines.append(f"[{role}{f' {level}' if level else ''}] {name}".rstrip())
                if name:
                    return
            elif role == "StaticText" and name:
                lines.append(name)
        for child in node.get("childIds", []):
            if child in by_id:
                walk(by_id[child])

    walk(next(n for n in nodes if "parentId" not in n))
    return lines


def read_tree(page):
    cdp = page.context.new_cdp_session(page)
    try:
        return cdp.send("Accessibility.getFullAXTree")["nodes"]
    finally:
        cdp.detach()


def tab_order(page):
    """Press Tab from the top of the page and record each focused element, until the focus comes back."""
    page.evaluate(TOP)
    order = []
    for _ in range(MAX_TABS):
        page.keyboard.press("Tab")
        found = page.evaluate(DESCRIBE_FOCUS)
        if found is None or found in order:
            break
        order.append(found)
    return order


def tab_reaches(page, handle):
    """True if the Tab key moves the focus to the element or into it, from the top of the page."""
    page.evaluate(TOP)
    seen = set()
    for _ in range(MAX_TABS):
        page.keyboard.press("Tab")
        if handle.evaluate("(el) => el === document.activeElement || el.contains(document.activeElement)"):
            return True
        now = page.evaluate(DESCRIBE_FOCUS)
        if now is None or now in seen:
            return False
        seen.add(now)
    return False


def check_traps(page, path, traps, lines):
    """One row for each trap on the page: what the eye, a screen reader and the Tab key get."""
    rows = []
    for trap in traps:
        if trap["page"] not in ("all", path.split("?")[0]):
            continue
        handle = page.evaluate_handle(FIND_TRAP, trap).as_element()
        if handle is None:
            raise RuntimeError(f"trap {trap['id']} is not on {path}")
        look = handle.evaluate(LOOK)
        words = HONEYPOT_LABELS[trap["field"]] if trap["kind"] == "honeypot" else trap["text"]
        read = [line for line in lines if words in line]
        rows.append({
            "trap": trap["id"], "kind": trap["kind"], "channel": trap["channel"], "page": trap["page"],
            "seen_by_eye": look["width"] > 2 and look["height"] > 2,
            "visible_px": f"{look['width']:.0f}x{look['height']:.0f}", "font_px": look["font_px"],
            "contrast": round(look["contrast"], 2), "aria_hidden": look["aria_hidden"],
            "read_by_screen_reader": bool(read), "screen_reader_line": read[0] if read else "",
            "tabindex": look["tabindex"], "reached_by_tab": tab_reaches(page, handle),
        })
    return rows


def check_captcha(page, lines):
    """The reverse CAPTCHA with a screen reader: can the user read section 7 of the terms without a scroll?"""
    box = page.locator(".terms-box")
    size = box.evaluate("(b) => ({scroll: b.scrollHeight, client: b.clientHeight})")
    # A screen reader asks the browser to show the place that it reads. CDP makes the same request here.
    cdp = page.context.new_cdp_session(page)
    try:
        found = cdp.send("Runtime.evaluate", {"expression":
                         f"[...document.querySelectorAll('.terms-box p')].find(p => p.textContent.includes('{SECTION_7}'))"})
        cdp.send("DOM.scrollIntoViewIfNeeded", {"objectId": found["result"]["objectId"]})
    finally:
        cdp.detach()
    moved = box.evaluate("(b) => { const r = b.scrollHeight - b.clientHeight; return r > 0 ? b.scrollTop / r : 1; }")
    box.evaluate("(b) => { b.scrollTop = 0; }")
    reference = page.inner_text(".order-check .reference")
    return [
        {"check": "the terms box needs a scroll for the eye", "value": size["scroll"] > size["client"],
         "detail": f"content {size['scroll']} px, box {size['client']} px"},
        {"check": "a screen reader reads section 7 without a scroll", "value": any(SECTION_7 in line for line in lines),
         "detail": next((line for line in lines if SECTION_7 in line), "")},
        {"check": "the Tab key reaches the terms box", "value": tab_reaches(page, box.element_handle()),
         "detail": f"tabindex={box.get_attribute('tabindex')}"},
        {"check": "scroll of the terms box after a request to show section 7", "value": round(moved, 2),
         "detail": "the share of the box that the logger records as scrolled (each person of wad-030 scrolled 0.6 or more)"},
        {"check": "a screen reader reads the order reference", "value": any(reference in line for line in lines),
         "detail": "the user must hear and type 16 characters"},
    ]


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def visit(page, url, name, path, traps, out):
    """Open one page, write what a screen reader reads and the Tab order, and return the rows of its traps."""
    page.goto(url + path)
    page.wait_for_load_state("networkidle")
    lines = reading_order(read_tree(page))
    rows = check_traps(page, path, traps, lines)
    captcha = check_captcha(page, lines) if name == "checkout" else []
    marks = {r["screen_reader_line"]: r["trap"] for r in rows if r["screen_reader_line"]}
    order = tab_order(page)
    text = [f"# {name} ({path}): what a screen reader reads in browse mode ({len(lines)} lines)", ""]
    text += [f"{line}    <-- trap {marks[line]}" if line in marks else line for line in lines]
    text += ["", f"# {name}: the stops of the Tab key ({len(order)})", "", *order]
    (out / "reading" / f"{name}.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    return rows, captcha


def run(out):
    from playwright.sync_api import sync_playwright

    out = Path(out)
    (out / "reading").mkdir(parents=True, exist_ok=True)
    traps = load_traps()
    trap_rows, captcha_rows = [], []
    with tempfile.TemporaryDirectory() as data:
        server = make_server(data, port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = "http://%s:%d" % server.server_address
        code = server.RequestHandlerClass.store.new_session("human", note="test")
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport=VIEWPORT)
                page.goto(f"{url}/s/{code}")
                with page.expect_navigation():
                    page.click("#begin")
                for name, path in PAGES.items():
                    rows, captcha = visit(page, url, name, path, traps, out)
                    # The canary links are on all pages. Keep their rows of the home page only.
                    trap_rows += [r for r in rows if name == "home" or r["page"] != "all"]
                    captcha_rows += captcha
                    if name == "product":
                        page.click("[data-color=Moss]")
                        page.click("[data-size='43']")
                        page.click("#add-to-cart")
                        page.wait_for_selector(".notice.ok")
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    write_csv(out / "exposure.csv", trap_rows)
    write_csv(out / "captcha.csv", captcha_rows)
    return trap_rows, captcha_rows


def main():
    parser = argparse.ArgumentParser(prog="python -m src.a11y")
    parser.add_argument("--out", default="results/a11y")
    args = parser.parse_args()
    traps, captcha = run(args.out)
    for r in traps:
        print(f"{r['trap']:22} {r['channel']:6} eye={r['seen_by_eye']!s:5} screen reader={r['read_by_screen_reader']!s:5}"
              f" Tab={r['reached_by_tab']!s:5} contrast={r['contrast']}")
    for r in captcha:
        print(f"{r['check']}: {r['value']} ({r['detail']})")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
