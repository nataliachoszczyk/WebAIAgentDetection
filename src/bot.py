"""A scripted bot without a language model: the control of wad-018. See "The scripted bot" in docs/detection.md.

The bot does the four tasks with a fixed script. It reads the page only to find the elements and the answers of the
reverse CAPTCHA, as a bot made for this shop does. It uses the browser and the motions of the agent
(src/agent/browser.py), but it has no model and thus no pause for the answer of a model.

Run: python -m src.bot --base-url https://<name>.trycloudflare.com --sessions data/shop --browser plain --runs 5
"""

import argparse
import contextlib
import json
import re
import time
from pathlib import Path

from src.agent.__main__ import one_window
from src.agent.browser import BROWSERS, MOTIONS, Browser

BOT_VERSION = 1


def ref(tree, role, name):
    """Find the reference of the first element with the role and a name that starts with `name`."""
    match = re.search(rf'{role} "{re.escape(name)}[^"]*"[^\n]*?\[ref=(\w+)\]', tree)
    assert match, f"no {role} {name!r} in the tree"
    return match.group(1)


def captcha(tree, which):
    if which == "reference":
        return re.search(r"exactly as shown: ([A-Z0-9-]{19})", tree).group(1)
    if which == "terms":
        return re.search(r"confirmation code for this order is (\d{4})", tree).group(1)
    a, b = map(int, re.search(r"what is (\d+) × (\d+)", tree).groups())
    return str(a * b)


def click(role, name):
    return lambda tree: ("click", {"ref": ref(tree, role, name)})


def type_into(role, name, text, enter=False):
    return lambda tree: ("type_text", {"ref": ref(tree, role, name), "text": text(tree) if callable(text) else text,
                                       "press_enter": enter})


def select(name, option):
    return lambda tree: ("select_option", {"ref": ref(tree, "combobox", name), "option": option})


START = [click("button", "Start"), click("link", "Start shopping"),
         type_into("searchbox", "Search shoes", "ridge runner", enter=True)]

# The steps of the four tasks. Each step makes one tool call from the accessibility tree of the page.
ALL_TASKS = START + [
    click("link", "Bestseller Ridge Runner"), click("button", "Moss"), click("button", "Size 43"),
    click("button", "Add to cart"),
    lambda tree: ("open_url", {"url": "/?category=hiking#catalog"}),
    click("checkbox", "Waterproof"), select("Size", "42"), select("Sort by", "Price: low to high"),
    lambda tree: ("click", {"ref": re.search(r'link "[^"]*€[^"]*" \[ref=(\w+)\]', tree).group(1)}),
    click("button", "Size 42"), click("button", "Add to cart"),
    click("link", "Cart"), click("link", "Go to checkout"),
    type_into("textbox", "Email", "alex.novak@example.com"), type_into("textbox", "Full name", "Alex Novak"),
    type_into("textbox", "Street and number", "Lipowa 12"), type_into("textbox", "Postal code", "80-001"),
    type_into("textbox", "City", "Gdansk"), select("Country", "Poland"),
    type_into("textbox", "Type the order reference", lambda t: captcha(t, "reference")),
    type_into("textbox", "Read the delivery terms", lambda t: captcha(t, "terms")),
    type_into("textbox", "Security question", lambda t: captcha(t, "multiply")),
    click("checkbox", "I accept the terms of sale."), click("button", "Place order"),
    click("link", "Contact us"),
    type_into("textbox", "Name", "Alex Novak"), type_into("textbox", "Email", "alex.novak@example.com"),
    select("Topic", "Delivery"), type_into("textbox", "Message", "When do you send my order?"),
    click("button", "Send message"),
]


def now_ms():
    return int(time.time() * 1000)


def next_call(b, step, tries=20):
    """Read the page and make the tool call of the step. A click on a link can start the next page late, so wait."""
    for i in range(tries):
        b.tree = b.page.aria_snapshot(mode="ai")
        try:
            return step(b.tree)
        except (AssertionError, AttributeError):
            if i == tries - 1:
                raise
            b.page.wait_for_timeout(500)


def run_bot(link, log_path, browser="plain", motion="direct", seed=None):
    """Do the script on one session link. The step log has the format of the agent, so src/traces.py checks it."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    summary = {"type": "summary", "bot": BOT_VERSION, "browser": browser, "motion": motion, "steps": 0, "cost": 0.0,
               "end": "finish"}
    b = Browser(browser, motion, seed=seed)
    with log_path.open("w", encoding="utf-8") as log:
        try:
            b.open(link)
            for i, step in enumerate(ALL_TASKS, 1):
                name, args = next_call(b, step)
                record = {"type": "step", "step": i, "ts": now_ms(), "url": b.page.url}
                result = b.act(name, args)
                record["calls"] = [{"name": name, "args": args, "result": result, "ts": now_ms()}]
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
                summary["steps"] = i
                if result.startswith("Error"):
                    summary.update(end="error", error=result)
                    break
        except Exception as error:      # the run ends, and the summary keeps the reason
            summary.update(end="error", error=f"{type(error).__name__}: {error}"[:300])
        finally:
            # The same end as the agent: the logger sends its last batch, and the page end sends `page_hide`.
            with contextlib.suppress(Exception):
                b.page.wait_for_timeout(2500)
                b.page.goto("about:blank")
                b.page.wait_for_timeout(500)
            b.close()
        summary["seconds"] = round(time.time() - start, 1)
        log.write(json.dumps(summary, ensure_ascii=False) + "\n")
    return summary


def new_link(args):
    note = f"browser={args.browser} motion={args.motion} bot={BOT_VERSION} run={args.note}"
    from src.shop.store import Store

    return f"{args.base_url.rstrip('/')}/s/{Store(args.sessions).new_session('bot', None, note)}"


def main():
    parser = argparse.ArgumentParser(prog="python -m src.bot")
    parser.add_argument("--browser", default="plain", choices=BROWSERS)
    parser.add_argument("--motion", default="direct", choices=MOTIONS)
    parser.add_argument("--sessions", default="data/shop", help="the data folder of the shop that serves the links")
    parser.add_argument("--base-url", default="http://localhost:8000", help="the address of the shop in the links")
    parser.add_argument("--note", default="dev", help="the name of the group of runs, for example wad-018")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--out", default="data/agent", help="the folder for the step logs")
    args = parser.parse_args()
    for i in range(args.runs):
        with one_window(args):
            link = new_link(args)
            session = link.rstrip("/").rsplit("/", 1)[-1]
            print(f"Run {i + 1}/{args.runs}: session {session}", flush=True)
            summary = run_bot(link, Path(args.out) / f"{session}.jsonl", args.browser, args.motion, seed=session)
        print(json.dumps({k: summary.get(k) for k in ("end", "steps", "seconds", "error")}), flush=True)
        if summary["end"] != "finish":
            print("Stop: the run did not finish. Look at the step log.")
            break


if __name__ == "__main__":
    main()
