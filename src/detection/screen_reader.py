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
from src.detection.report import INK, METHODS, MUTED, WHO, _style, markdown, title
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
EXPOSURE = {"seen_by_eye": "Seen by the eye", "read_by_screen_reader": "Read by a screen reader",
            "reached_by_tab": "Reached by the Tab key"}
TOUCHED = {"people": "Touched: people without a screen reader", "screen reader": "Touched: people with a screen reader",
           "agents": "Touched: LLM agents"}
NONE_YET = "No screen reader session is in the data yet."
# The kinds of fig_screen_reader_setups.png: the LLM agents in each setup of the browser and the motion, and the bot.
# One blue for each setup, light to dark, checked with the palette validator; the marker repeats the setup.
SETUP_KINDS = {
    "people": KINDS["people"],
    "screen reader": KINDS["screen reader"],
    "plain/direct": ("LLM agents (plain/direct)", "#1d4f9e", "s"),
    "hidden/direct": ("LLM agents (hidden/direct)", "#2f80e0", "v"),
    "hidden/human": ("LLM agents (hidden/human)", "#70b8f5", "p"),
    "bot": ("Scripted bot", WHO["bot"][1], "^"),
}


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


def by_setup(sp, pred):
    """The decisions with the kinds of SETUP_KINDS: the agents get the kind of their setup, and the bot is added."""
    bot = pred[(pred.scheme == "all") & (pred.label == "bot")].assign(kind="bot")
    rows = pd.concat([sp, bot], ignore_index=True)
    agents = rows.kind == "agents"
    rows.loc[agents, "kind"] = rows.loc[agents, "group"].str.split().str[-1]
    return rows


def setup_rate_table(rows):
    """The rates of each method for the people, the screen reader sessions, each setup of the agents and the bot."""
    out = []
    for method in RATE_METHODS:
        for kind in SETUP_KINDS:
            g = rows[(rows.method == method) & (rows.kind == kind)]
            k, n = int(g.flag.sum()), len(g)
            low, high = clopper_pearson(k, n)
            out.append({"method": method, "kind": kind, "flagged": k, "sessions": n,
                        "rate": k / n if n else np.nan, "low": low, "high": high})
    return pd.DataFrame(out)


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


def fig_rates(rates, path, kinds=KINDS, text="False alarms for people with and without a screen reader, and"
              " detection of the LLM agents"):
    """For each method: the false alarms with and without a screen reader, and the detection rate of the agents."""
    many = len(kinds) > 3
    fig, ax = plt.subplots(figsize=(7.6 if many else 7.4, (0.8 if many else 0.55) * len(RATE_METHODS) + 1.3))
    offsets = dict(zip(kinds, np.linspace(-0.3, 0.3, len(kinds)) if many else [-0.24, 0.0, 0.24]))
    for i, method in enumerate(RATE_METHODS):
        for kind, dy in offsets.items():
            r = rates[(rates.method == method) & (rates.kind == kind)].iloc[0]
            if not r.sessions:
                continue
            _, color, marker = kinds[kind]
            y = i + dy
            ax.plot([100 * r.low, 100 * r.high], [y, y], color=color, linewidth=1.6 if many else 2,
                    solid_capstyle="round")
            ax.plot(100 * r.rate, y, marker, markersize=6 if many else 7, color=color, markeredgecolor="white",
                    markeredgewidth=1.2 if many else 1.5)
            ax.annotate(f"{r.flagged}/{r.sessions}", (100 * r.high, y), xytext=(4, 0), textcoords="offset points",
                        va="center", fontsize=6.5 if many else 7.5, color=INK)
    ax.set_yticks(range(len(RATE_METHODS)), [NAMES[m] for m in RATE_METHODS], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(-2, 114)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Sessions flagged as an agent (%), with 95% Clopper-Pearson interval\n"
                  "(people: false alarm rate; agents" + (" and bot" if many else "") + ": detection rate)", fontsize=8.5)
    _style(ax)
    handles = [plt.Line2D([], [], marker=m, color=c, linewidth=2, markersize=7, markeredgecolor="white")
               for _, c, m in kinds.values()]
    ax.legend(handles, [n for n, _, _ in kinds.values()], loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3,
              frameon=False, fontsize=7.5 if many else 8)
    title(fig, text)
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


def caption_setups(rates):
    def r(method, kind):
        return rates[(rates.method == method) & (rates.kind == kind)].iloc[0]

    def cells(method):
        return ", ".join(f"{k} {r(method, k).flagged}/{r(method, k).sessions}" for k in SETUP_KINDS)

    text = ("The rates of fig_screen_reader.png with the LLM agents split into the three setups of the browser and"
            f" the motion, and the scripted bot. Baseline: {cells('webdriver')}. Behavior: {cells('behavior')}."
            f" Behavior, keys only: {cells('behavior: keys')}. Behavior, rhythm only: {cells('behavior: rhythm')}.")
    if r("webdriver", "hidden/direct").flagged == 0 and r("webdriver", "plain/direct").flagged:
        text += " Thus the webdriver check finds only the plain browser."
    if r("behavior: rhythm", "hidden/human").rate < r("behavior: rhythm", "hidden/direct").rate:
        text += " The human motion makes the keys and the rhythm less clear, but the full behavioral detector finds it."
    return text


def trap_display(traps):
    """The trap table of `report.md`: yes or no for the exposure, and the touches of each kind of user."""
    shown = traps.drop(columns="contrast").rename(columns={**EXPOSURE, **TOUCHED, "trap": "Trap", "channel": "Channel"})
    for col in EXPOSURE.values():
        shown[col] = shown[col].map({True: "yes", False: "no"}).fillna("-")
    return shown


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


def fig_scores(sp, path, kinds=KINDS):
    """The score of each session of the two fitted methods, for each kind of user, with the threshold 0.5."""
    methods = ["behavior", "captcha"]
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 0.62 * len(kinds) + 0.8), sharey=True)
    rng = np.random.default_rng(0)
    order = list(kinds)
    for ax, method in zip(axes, methods):
        rows = sp[(sp.method == method) & sp.decided]
        for i, kind in enumerate(order):
            g = rows[rows.kind == kind]
            name, color, marker = kinds[kind]
            ax.scatter(g.score, i + rng.uniform(-0.17, 0.17, len(g)), s=50 if kind == "screen reader" else 34,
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
    axes[0].set_yticks(range(len(order)), [f"{kinds[k][0]}\n(n={counts.get(k, 0)})" for k in order], fontsize=7.5)
    axes[0].invert_yaxis()
    title(fig, "Score of each session: people with a screen reader next to people, the LLM agents in each setup"
          " and the bot" if len(kinds) > 3 else "Score of each session: people with a screen reader next to people"
          " and LLM agents")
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
        setups = ", ".join(f"{k} from {rows[rows.kind == k].score.min():.2f}" for k in SETUP_KINDS
                           if "/" in k and (rows.kind == k).any())
        parts.append(f"{NAMES[method]}: screen reader sessions {own.score.min():.2f} to {own.score.max():.2f}"
                     f" (people without a screen reader up to {people.score.max():.2f}; LLM agents {setups}).")
    text = "The score of each session of the two fitted layers. " + " ".join(parts)
    return text if (sp.kind == "screen reader").any() else f"{text} {NONE_YET}"


def write(out, data_dir, a11y_dir, detectors_, sessions, labels, pred, layers):
    """Measure the screen reader sessions, write the tables and the figures, and add a section to `report.md`."""
    sr_sessions, sr_labels, checks = load(data_dir)
    sp = predict(detectors_, sessions, labels, sr_sessions, sr_labels, pred, layers)
    rates = rate_table(sp)
    traps = trap_table(sp, sessions, sr_sessions, read_exposure(a11y_dir))
    own = session_table(sp, checks)
    rates.to_csv(out / "screen_reader_rates.csv", index=False)
    traps.to_csv(out / "screen_reader_traps.csv", index=False)
    own.to_csv(out / "screen_reader_sessions.csv", index=False)
    rows = by_setup(sp, pred)
    setups = setup_rate_table(rows)
    setups.to_csv(out / "screen_reader_rates_setups.csv", index=False)

    figures = {
        "fig_screen_reader.png": (lambda p: fig_rates(rates, p), caption_rates(rates)),
        "fig_screen_reader_setups.png": (lambda p: fig_rates(setups, p, SETUP_KINDS, "False alarms for people with"
                                                             " and without a screen reader, and detection of the"
                                                             " agents in each setup and of the bot"),
                                         caption_setups(setups)),
        "fig_screen_reader_scores.png": (lambda p: fig_scores(rows, p, SETUP_KINDS), caption_scores(rows)),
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
    lines += ["### The traps for a screen reader", "",
              "The exposure columns come from `python -m src.a11y` (`results/a11y/exposure.csv`). Each \"Touched\" cell:"
              " the sessions that touched the trap / the sessions that showed its page. The second number is often lower"
              " than the number of sessions: a session that stopped before a page never showed the traps of this page.", "",
              markdown(trap_display(traps)), "", caption_traps(traps), "", "### Each screen reader session", ""]
    lines += [markdown(own), ""] if len(own) else [NONE_YET, ""]
    with open(out / "report.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {name: caption for name, (_, caption) in figures.items()}
