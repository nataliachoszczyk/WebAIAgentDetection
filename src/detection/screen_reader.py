"""wad-023: the cost of the detectors for people with a screen reader. See "The cost for screen reader users" in docs/detection.md.

A screen reader user is a person, so each flag is a false alarm. No detector uses these sessions for its fit. Each
fitted detector is fitted on all people and agents of the main measurement, as a site fits on the data of its users.
The people without a screen reader and the agents keep their decisions of the scheme `all` (leave one out).
"""

import csv
from pathlib import Path

import numpy as np
import pandas as pd

from src.detection import split
from src.detection.evaluate import TRAPS, _seen, _target, clopper_pearson, combine
from src.detection.report import BLUES, INK, METHODS, MUTED, WHO, _style, markdown
from src.traces import check_events, read_jsonl

import matplotlib.pyplot as plt  # noqa: E402  (report.py selects the Agg backend)

LABEL = "screen_reader"
# The colors of the three kinds of user, checked with the palette validator for color vision deficiency.
# The marker shape repeats the kind for readers without color.
KINDS = {
    "people": ("People without a screen reader", WHO["people"][1], "o"),
    "screen reader": ("People with a screen reader", "#e24d8b", "D"),
    "agents": ("LLM agents", WHO["agents"][1], "s"),
}
RATE_METHODS = ["webdriver", "traps", "captcha", "behavior", "behavior: mouse", "behavior: keys", "behavior: rhythm",
                "behavior: scroll", "any layer"]
NAMES = {**METHODS, "behavior: mouse": "Behavior: mouse only", "behavior: keys": "Behavior: keys only",
         "behavior: scroll": "Behavior: scroll only"}
EXPOSURE = {"seen_by_eye": "Seen by\nthe eye", "read_by_screen_reader": "Read by a\nscreen reader",
            "reached_by_tab": "Reached by\nthe Tab key"}
TOUCHED = {"people": "People without\na screen reader", "screen reader": "People with\na screen reader",
           "agents": "LLM agents"}
NONE_YET = "No screen reader session is in the data yet."
MOUSE_EVENTS = {"pointer_move", "pointer_down", "pointer_up", "wheel"}
CONTROL_METHODS = ["behavior", "behavior: mouse", "behavior: keys", "behavior: rhythm", "behavior: scroll", "captcha"]


def load(data_dir):
    """The screen reader sessions for the detectors, their label table and the measures of their logs."""
    sessions, labels = split.load(data_dir, labels=(LABEL,))
    checks = [{"session": code, **check_events(read_jsonl(Path(data_dir) / "events" / f"{code}.jsonl"))}
              for code in labels.session]
    return sessions, labels, pd.DataFrame(checks)


def predict(detectors_, sessions, labels, sr_sessions, sr_labels, pred, layers):
    """The decisions for the screen reader sessions, next to the scheme `all` of the people and the agents."""
    known = labels[labels.label.isin(["human", "agent"])]
    rows = []
    for det in detectors_:
        det.fit([sessions[c] for c in known.session], _target(known))
        rows += [{"session": c, "method": det.name, "scheme": "all", **vars(det(sr_sessions[c]))} for c in sr_labels.session]
    columns = list(pred.columns)
    own = pd.DataFrame(rows, columns=["session", "method", "scheme", "score", "flag", "decided", "reason"])
    own = own.merge(sr_labels, on="session")
    if len(own):
        own = combine(own[[c for c in columns if c in own.columns]], "any layer", layers)
    others = pred[(pred.scheme == "all") & pred.label.isin(["human", "agent"])]
    out = pd.concat([others, own], ignore_index=True)
    out["kind"] = out.label.map({"human": "people", "agent": "agents", LABEL: "screen reader"})
    return out


def rate_table(sp):
    rows = []
    for method in RATE_METHODS:
        for kind in KINDS:
            g = sp[(sp.method == method) & (sp.kind == kind)]
            k, n = int(g.flag.sum()), len(g)
            low, high = clopper_pearson(k, n)
            rows.append({"method": method, "kind": kind, "flagged": k, "sessions": n,
                         "rate": k / n if n else np.nan, "low": low, "high": high})
    return pd.DataFrame(rows)


def session_table(sp, checks):
    """One row for each screen reader session: what the person did, and the score and the decision of each method."""
    if checks.empty:
        return pd.DataFrame(columns=["session"])
    own = sp[sp.kind == "screen reader"]
    scores = own.pivot_table(index="session", columns="method", values="score", aggfunc="first")
    scores = scores[[m for m in RATE_METHODS if m in scores.columns]].round(2)
    flags = own.pivot_table(index="session", columns="method", values="flag", aggfunc="first")
    flagged = flags.apply(lambda r: ";".join(m for m in RATE_METHODS if m in r.index and r[m]), axis=1)
    keep = ["session", "minutes", "pages", "ordered", "contact", "task1_ok", "task2_ok", "captcha_ok", "captcha_tries",
            "key_chars", "pointer_moves", "traps"]
    table = checks[keep].set_index("session")
    table["flagged by"] = flagged
    return table.join(scores.add_prefix("score: ")).reset_index()


def read_exposure(a11y_dir):
    path = Path(a11y_dir) / "exposure.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as f:
        return {row["trap"]: row for row in csv.DictReader(f)}


def trap_table(sp, sessions, sr_sessions, exposure):
    """For each trap: the automated exposure check, and the sessions of each kind that touched it / showed its page."""
    every = {**sessions, **sr_sessions}
    rows = sp[sp.method == "traps"]
    out = []
    for t in TRAPS:
        row = {"trap": t["id"], "channel": t["channel"]}
        for col in EXPOSURE:
            row[col] = (exposure[t["id"]][col] == "True") if exposure else np.nan
        row["contrast"] = float(exposure[t["id"]]["contrast"]) if exposure else np.nan
        for kind in TOUCHED:
            g = rows[rows.kind == kind]
            seen = sum(_seen(every[c], t) for c in g.session)
            hit = int(g.reason.fillna("").str.split(";").map(lambda h: t["id"] in h).sum())
            row[kind] = f"{hit}/{seen}"
        out.append(row)
    return pd.DataFrame(out)


def _share(text):
    k, n = map(int, text.split("/"))
    return k / n if n else np.nan


def fig_rates(rates, path):
    """For each method: the false alarms with and without a screen reader, and the detection rate of the agents."""
    fig, ax = plt.subplots(figsize=(7.4, 0.55 * len(RATE_METHODS) + 1.3))
    offsets = {"people": -0.24, "screen reader": 0.0, "agents": 0.24}
    for i, method in enumerate(RATE_METHODS):
        for kind, dy in offsets.items():
            r = rates[(rates.method == method) & (rates.kind == kind)].iloc[0]
            if not r.sessions:
                continue
            _, color, marker = KINDS[kind]
            y = i + dy
            ax.plot([100 * r.low, 100 * r.high], [y, y], color=color, linewidth=2, solid_capstyle="round")
            ax.plot(100 * r.rate, y, marker, markersize=7, color=color, markeredgecolor="white", markeredgewidth=1.5)
            ax.annotate(f"{r.flagged}/{r.sessions}", (100 * r.high, y), xytext=(5, 0), textcoords="offset points",
                        va="center", fontsize=7.5, color=INK)
    ax.set_yticks(range(len(RATE_METHODS)), [NAMES[m] for m in RATE_METHODS], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(-2, 114)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Sessions flagged as an agent (%), with 95% Clopper-Pearson interval\n"
                  "(people: false alarm rate; LLM agents: detection rate)", fontsize=8.5)
    _style(ax)
    handles = [plt.Line2D([], [], marker=m, color=c, linewidth=2, markersize=7, markeredgecolor="white")
               for _, c, m in KINDS.values()]
    ax.legend(handles, [n for n, _, _ in KINDS.values()], loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3,
              frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_rates(rates):
    def r(method, kind):
        return rates[(rates.method == method) & (rates.kind == kind)].iloc[0]

    people, own = r("any layer", "people"), r("any layer", "screen reader")
    text = (f"False alarms of each method for people without a screen reader ({people.sessions} sessions, leave one"
            f" out) and with a screen reader ({own.sessions} sessions, fit on all people and agents), and the detection"
            " rate of the LLM agents.")
    if not own.sessions:
        return f"{text} {NONE_YET}"
    alarms = [f"{NAMES[m]} {r(m, 'screen reader').flagged}/{own.sessions}" for m in RATE_METHODS
              if r(m, "screen reader").flagged]
    text += (" With a screen reader: " + (", ".join(alarms) if alarms else "no method gave a false alarm") + "."
             f" Without a screen reader, any layer gave {people.flagged}/{people.sessions}.")
    if own.flagged > people.flagged / max(people.sessions, 1) * own.sessions:
        text += (f" Thus the detectors cost screen reader users more false alarms, but with {own.sessions} sessions"
                 f" the 95% interval of the rate is {own.low:.0%} to {own.high:.0%}.")
    else:
        text += f" With {own.sessions} sessions, the 95% upper limit of the false alarm rate is {own.high:.0%}."
    return text


def fig_traps(traps, path):
    """Left: the automated check of the exposure of each trap. Right: the sessions that touched the trap."""
    names = [f"{t} ({c})" for t, c in zip(traps.trap, traps.channel)]
    fig, (left, right) = plt.subplots(1, 2, figsize=(8.6, 0.42 * len(traps) + 1.7),
                                      gridspec_kw={"width_ratios": [len(EXPOSURE), len(TOUCHED)], "wspace": 0.06})
    known = traps[list(EXPOSURE)].notna().all().all()
    if known:
        yes = traps[list(EXPOSURE)].astype(float).to_numpy()
        left.imshow(yes, cmap=plt.matplotlib.colors.ListedColormap(["#f2f2f2", "#1757ac"]), vmin=0, vmax=1,
                    aspect="auto")
        for (i, j), v in np.ndenumerate(yes):
            text = "yes" if v else "no"
            if v and j == 0 and float(traps.contrast.iloc[i]) < 3:
                text += f"\n(contrast {float(traps.contrast.iloc[i]):.2f}:1)"
            left.text(j, i, text, ha="center", va="center", fontsize=7.5, color="white" if v else MUTED)
    else:
        left.imshow(np.zeros((len(traps), len(EXPOSURE))), cmap=plt.matplotlib.colors.ListedColormap(["#f2f2f2"]),
                    aspect="auto")
        left.text(1, len(traps) / 2 - 0.5, "run python -m src.a11y", ha="center", va="center", fontsize=8, color=MUTED)
    left.set_xticks(range(len(EXPOSURE)), list(EXPOSURE.values()), fontsize=7.5)
    left.set_yticks(range(len(traps)), names, fontsize=7.5)
    left.set_title("Automated check (Chromium)", fontsize=8.5, color=INK)

    shares = traps[list(TOUCHED)].map(_share).to_numpy(float)
    image = right.imshow(np.nan_to_num(shares, nan=0), cmap=BLUES, vmin=0, vmax=1, aspect="auto")
    for (i, j), v in np.ndenumerate(shares):
        text = traps[list(TOUCHED)].iloc[i, j]
        right.text(j, i, "no sessions" if text == "0/0" else text, ha="center", va="center", fontsize=7.5,
                   color="white" if v > 0.6 else INK)
    right.set_xticks(range(len(TOUCHED)), list(TOUCHED.values()), fontsize=7.5)
    right.set_yticks([])
    right.set_title("Sessions that touched the trap / sessions that showed its page", fontsize=8.5, color=INK)
    for ax in (left, right):
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        ax.tick_params(which="both", length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_yticks(np.arange(-0.5, len(traps)), minor=True)
        ax.grid(which="minor", axis="y", color="white", linewidth=2)
    bar = fig.colorbar(image, ax=right, fraction=0.05, pad=0.03)
    bar.set_label("Share of the sessions that touched the trap", fontsize=7.5)
    bar.ax.tick_params(labelsize=7)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_traps(traps):
    read = traps[traps.read_by_screen_reader == True]  # noqa: E712  (the column has NaN without the check)
    hidden_read = read[read.seen_by_eye == False]  # noqa: E712
    text = "The traps for a screen reader. "
    if traps.read_by_screen_reader.notna().all():
        tab = int((traps.reached_by_tab == True).sum())  # noqa: E712
        text += (f"A screen reader reads {len(read)} of {len(traps)} traps, and {len(hidden_read)} of these are not"
                 f" seen by the eye: {', '.join(hidden_read.trap)}. The Tab key reaches {tab} traps. ")
    own = traps["screen reader"].map(lambda v: tuple(map(int, v.split("/"))))
    if own.map(lambda p: p[1]).max() == 0:
        return text + NONE_YET
    hits = [f"{t} {v}" for t, v, p in zip(traps.trap, traps["screen reader"], own) if p[0]]
    people = sum(int(v.split("/")[0]) for v in traps["people"])
    return text + ("With a screen reader, the people touched: " + (", ".join(hits) if hits else "no trap") + "."
                   f" Without a screen reader: {people} touches.")


def fig_scores(sp, path):
    """The score of each session of the two fitted layers, for each kind of user, with the threshold 0.5."""
    methods = ["behavior", "captcha"]
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 2.6), sharey=True)
    rng = np.random.default_rng(0)
    order = list(KINDS)
    for ax, method in zip(axes, methods):
        rows = sp[(sp.method == method) & sp.decided]
        for i, kind in enumerate(order):
            g = rows[rows.kind == kind]
            name, color, marker = KINDS[kind]
            ax.scatter(g.score, i + rng.uniform(-0.17, 0.17, len(g)), s=34 if kind == "screen reader" else 22,
                       marker=marker, color=color, edgecolor="white", linewidth=0.8, zorder=3)
            no = int(((sp.method == method) & (sp.kind == kind) & ~sp.decided).sum())
            if no:
                ax.annotate(f"{no} without data", (1.02, i), xytext=(2, 0), textcoords="offset points", va="center",
                            fontsize=6.5, color=MUTED, annotation_clip=False)
        ax.axvline(0.5, color=MUTED, linestyle="--", linewidth=1)
        ax.set_xlim(-0.02, 1.02)
        ax.set_title(NAMES[method], fontsize=9, color=INK)
        ax.set_xlabel("Probability of an agent (agent at 0.5 or more)", fontsize=8)
        _style(ax)
    counts = sp[sp.method == "behavior"].kind.value_counts()
    axes[0].set_yticks(range(len(order)), [f"{KINDS[k][0]}\n(n={counts.get(k, 0)})" for k in order], fontsize=7.5)
    axes[0].invert_yaxis()
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_scores(sp):
    parts = []
    for method in ["behavior", "captcha"]:
        rows = sp[(sp.method == method) & sp.decided]
        own, people = rows[rows.kind == "screen reader"], rows[rows.kind == "people"]
        if own.empty:
            parts.append(f"{NAMES[method]}: no screen reader session has data.")
            continue
        parts.append(f"{NAMES[method]}: screen reader sessions {own.score.min():.2f} to {own.score.max():.2f}"
                     f" (people without a screen reader up to {people.score.max():.2f}, LLM agents from"
                     f" {rows[rows.kind == 'agents'].score.min():.2f}).")
    text = "The score of each session of the two fitted layers. " + " ".join(parts)
    return text if (sp.kind == "screen reader").any() else f"{text} {NONE_YET}"


def without_mouse(session):
    """The session without the events of the mouse: the closest copy of a keyboard user that the people data gives.

    A click from the keyboard (Enter on a link) still gives a `click` event, so the `click` events stay.
    """
    return split.Session(f"{session.code}:no-mouse", session.part,
                         [e for e in session.events if e["type"] not in MOUSE_EVENTS], session.fingerprint)


def mouse_control(detectors_, sessions, labels):
    """Each person scored twice by a fit without this person: the recorded session and the session without the mouse."""
    known = labels[labels.label.isin(["human", "agent"])]
    rows = []
    for det in detectors_:
        if det.name not in CONTROL_METHODS:
            continue
        for code in known.session[known.label == "human"]:
            rest = known[known.session != code]
            det.fit([sessions[c] for c in rest.session], _target(rest))
            recorded, keyboard = det(sessions[code]), det(without_mouse(sessions[code]))
            rows.append({"session": code, "method": det.name, "recorded": recorded.score, "without_mouse": keyboard.score,
                         "flag_recorded": recorded.flag, "flag_without_mouse": keyboard.flag})
    return pd.DataFrame(rows)


def fig_mouse(control, path):
    """For each fitted method: the score of each person with and without the mouse events, joined by a line."""
    methods = [m for m in CONTROL_METHODS if m in set(control.method)]
    fig, ax = plt.subplots(figsize=(7.4, 0.5 * len(methods) + 1.2))
    color = KINDS["people"][1]
    rng = np.random.default_rng(0)
    for i, method in enumerate(methods):
        g = control[control.method == method]
        y = i + rng.uniform(-0.16, 0.16, len(g))
        for a, b, yy in zip(g.recorded, g.without_mouse, y):
            ax.plot([a, b], [yy, yy], color="#c7c7c7", linewidth=0.8, zorder=1)
        # The ring is larger than the dot, so that a score that does not change shows both marks.
        ax.scatter(g.without_mouse, y, s=46, facecolor="white", edgecolor=color, linewidth=1.4, zorder=3)
        ax.scatter(g.recorded, y, s=16, color=color, edgecolor="white", linewidth=0.6, zorder=4)
        ax.annotate(f"{int(g.flag_without_mouse.sum())}/{len(g)} flagged", (1.03, i), va="center", fontsize=7.5,
                    color=INK, annotation_clip=False)
    ax.axvline(0.5, color=MUTED, linestyle="--", linewidth=1)
    ax.set_yticks(range(len(methods)), [NAMES[m] for m in methods], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(-0.02, 1.02)
    ax.set_xlabel("Probability of an agent (agent at 0.5 or more), each person fitted out", fontsize=8.5)
    _style(ax)
    handles = [plt.Line2D([], [], marker="o", linestyle="", color=color, markeredgecolor="white", markersize=7),
               plt.Line2D([], [], marker="o", linestyle="", markerfacecolor="white", markeredgecolor=color,
                          markeredgewidth=1.4, markersize=7)]
    ax.legend(handles, ["Session of a person as recorded", "The same session without mouse events"],
              loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=2, frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_mouse(control):
    def flagged(method, col):
        g = control[control.method == method]
        return int(g[col].sum()), len(g)

    parts = [f"{NAMES[m]} {flagged(m, 'flag_recorded')[0]} -> {flagged(m, 'flag_without_mouse')[0]}"
             for m in CONTROL_METHODS if m in set(control.method)]
    k, n = flagged("behavior", "flag_without_mouse")
    text = ("A control without a screen reader: the sessions of the people without the events of the mouse, as of a"
            f" user who uses only the keyboard. False alarms of {n} people, recorded -> without the mouse: "
            + ", ".join(parts) + ".")
    if k >= n / 2:
        text += (" Thus the behavioral detector takes the missing mouse for a sign of an agent, and a keyboard user"
                 " gets a false alarm.")
    return text


def write(out, data_dir, a11y_dir, detectors_, sessions, labels, pred, layers):
    """Measure the screen reader sessions, write the tables and the figures, and add a section to `report.md`."""
    sr_sessions, sr_labels, checks = load(data_dir)
    sp = predict(detectors_, sessions, labels, sr_sessions, sr_labels, pred, layers)
    rates = rate_table(sp)
    traps = trap_table(sp, sessions, sr_sessions, read_exposure(a11y_dir))
    own = session_table(sp, checks)
    control = mouse_control(detectors_, sessions, labels)
    rates.to_csv(out / "screen_reader_rates.csv", index=False)
    traps.to_csv(out / "screen_reader_traps.csv", index=False)
    own.to_csv(out / "screen_reader_sessions.csv", index=False)
    control.round(3).to_csv(out / "screen_reader_no_mouse.csv", index=False)

    figures = {
        "fig_screen_reader.png": (lambda p: fig_rates(rates, p), caption_rates(rates)),
        "fig_screen_reader_traps.png": (lambda p: fig_traps(traps, p), caption_traps(traps)),
        "fig_screen_reader_scores.png": (lambda p: fig_scores(sp, p), caption_scores(sp)),
        "fig_screen_reader_no_mouse.png": (lambda p: fig_mouse(control, p), caption_mouse(control)),
    }
    for name, (draw, _) in figures.items():
        draw(out / name)

    shown = rates.assign(value=rates.apply(
        lambda r: f"{r.flagged}/{r.sessions} = {r.rate:.0%} [{r.low:.0%}, {r.high:.0%}]" if r.sessions else "-", axis=1))
    shown = shown.pivot_table(index="method", columns="kind", values="value", aggfunc="first")
    shown = shown.reindex(RATE_METHODS)[list(KINDS)]
    shown.index = [NAMES[m] for m in shown.index]
    shown.columns = [KINDS[k][0] for k in shown.columns]
    lines = ["", "## The cost for screen reader users (wad-023)", "",
             "People with a screen reader are people, so each flag is a false alarm. No detector uses their sessions"
             " for its fit. Each fitted detector is fitted on all people and agents; the people without a screen"
             " reader and the agents keep their decisions of the scheme `all`. See \"The cost for screen reader"
             " users\" in `docs/detection.md`.", "",
             "Each cell: flagged / sessions = rate [95% Clopper-Pearson interval].", "",
             markdown(shown.rename_axis("Method").reset_index()), ""]
    for name, (_, caption) in figures.items():
        lines += [f"![{name}]({name})", "", f"**{name}.** {caption}", ""]
    shares = control.groupby("method").agg(
        people=("session", "size"), recorded=("flag_recorded", "sum"), without_mouse=("flag_without_mouse", "sum"),
        median_recorded=("recorded", "median"), median_without_mouse=("without_mouse", "median"))
    shares = shares.reindex([m for m in CONTROL_METHODS if m in shares.index]).reset_index()
    shares["method"] = shares.method.map(NAMES)
    lines += ["### Control: the people without the mouse events", "",
              "False alarms and median scores of each fitted method, for the recorded sessions of the people and for the"
              " same sessions without `pointer_move`, `pointer_down`, `pointer_up` and `wheel` events.", "",
              markdown(shares), ""]
    lines += ["### Exposure of the traps and the sessions that touched them", "",
              "The first columns come from `python -m src.a11y` (`results/a11y/exposure.csv`).", "",
              markdown(traps), "", "### Each screen reader session", ""]
    lines += [markdown(own), ""] if len(own) else [NONE_YET, ""]
    with open(out / "report.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {name: caption for name, (_, caption) in figures.items()}
