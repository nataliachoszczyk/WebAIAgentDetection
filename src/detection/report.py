"""The figures and the tables of wad-031, with captions made from the numbers (wad-019).

All numbers in the captions come from the tables of this run. Thus a run on new data gives new captions.
"""

import textwrap

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

METHODS = {
    "webdriver": "Baseline (webdriver)",
    "traps": "Traps",
    "captcha": "Reverse CAPTCHA",
    "behavior": "Behavior",
    "behavior: rhythm": "Behavior: rhythm only",
    "any layer": "Any of the 3 layers",
}
# The ablation of the behavioral detector: only one group of features (BEHAVIOR_GROUPS in detectors.py).
ABLATION = ["behavior", "behavior: mouse", "behavior: keys", "behavior: rhythm", "behavior: scroll"]
# Categorical colors in a fixed order (checked for color vision deficiency). The values are also written as text.
WHO = {"agents": ("LLM agents (TPR)", "#257de0"), "bot": ("Scripted bot (TPR)", "#00b894"),
       "people": ("People (FPR)", "#f47230")}
INK, MUTED, GRID = "#191919", "#666666", "#e5e5e5"
BLUES = matplotlib.colors.LinearSegmentedColormap.from_list("blues", ["#f4f8fd", "#9dc8f7", "#257de0", "#0e3d7e"])


def _wrap(name, width=12):
    return textwrap.fill(name, width)


def title(fig, text):
    """The title of a figure, at the top left, above the legend."""
    fig.suptitle(text, x=0.01, ha="left", fontsize=10, color=INK)


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _side_legend(ax, handles, labels):
    """A legend in a frame at the right of the plot, outside the data."""
    legend = ax.legend(handles, labels, loc="upper left", bbox_to_anchor=(1.02, 1.0), fontsize=8, frameon=True,
                       borderpad=0.8, labelspacing=0.8)
    legend.get_frame().set(edgecolor=MUTED, linewidth=0.8, facecolor="white")


def _rate(table, method, scheme, who):
    row = table[(table.method == method) & (table.scheme == scheme) & (table.who == who)]
    return row.iloc[0] if len(row) else None


def fig_rates(rates, path, scheme="test"):
    """The main figure: for each method, the share of flagged agents, bot runs and people, with 95% intervals."""
    methods = [m for m in METHODS if m in set(rates.method)]
    fig, ax = plt.subplots(figsize=(7.0, 0.62 * len(methods) + 1.2))
    offsets = {"agents": -0.22, "bot": 0.0, "people": 0.22}
    for i, method in enumerate(methods):
        for who, dy in offsets.items():
            r = _rate(rates, method, scheme, who)
            if r is None:
                continue
            y = i + dy
            color = WHO[who][1]
            ax.plot([100 * r.low, 100 * r.high], [y, y], color=color, linewidth=2, solid_capstyle="round")
            ax.plot(100 * r.rate, y, "o", markersize=7, color=color, markeredgecolor="white", markeredgewidth=1.5)
            ax.annotate(f"{r.flagged}/{r.sessions}", (100 * r.high, y), xytext=(5, 0), textcoords="offset points",
                        va="center", fontsize=7.5, color=INK)
    ax.set_yticks(range(len(methods)), [METHODS[m] for m in methods])
    ax.invert_yaxis()
    ax.set_xlim(0, 112)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("Sessions flagged as an agent (%), with 95% Clopper-Pearson interval")
    _style(ax)
    handles = [plt.Line2D([], [], marker="o", color=c, linewidth=2, markersize=7) for _, c in WHO.values()]
    ax.legend(handles, [n for n, _ in WHO.values()], loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3,
              frameon=False, fontsize=8)
    title(fig, f"Detection rate and false alarm rate of each method ({scheme} part)")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_rates(rates, scheme="test"):
    def part(method):
        a, p, b = (_rate(rates, method, scheme, w) for w in ("agents", "people", "bot"))
        text = f"{METHODS[method]}: {a.flagged}/{a.sessions} agent sessions ({a.rate:.0%})"
        if b is not None:
            text += f", {b.flagged}/{b.sessions} bot runs"
        return text + f", {p.flagged}/{p.sessions} false alarms (upper 95% limit {p.high:.0%})."

    methods = [m for m in METHODS if m in set(rates.method)]
    people = _rate(rates, methods[0], scheme, "people")
    return (f"Detection rate and false alarm rate of each method ({scheme} part). "
            + " ".join(part(m) for m in methods)
            + f" Only {people.sessions} people are in this part, so no method can show an FPR upper limit below"
              f" {people.high:.0%}.")


def setup_name(row):
    if row.label == "human":
        return "people"
    family = "Claude" if str(row.model).startswith("anthropic/") else ("bot" if row.label == "bot" else "small models")
    return f"{family} {row.browser}/{row.motion}"


def fig_groups(table, labels, path):
    """The detection rate of each method for each model and setup (scheme `all`)."""
    rows = table[table.scheme == "all"].copy()
    order = (labels.drop_duplicates("group").assign(k=lambda d: d.label.map({"human": 0, "agent": 1, "bot": 2}))
             .sort_values(["k", "model", "browser", "motion"]).group.tolist())
    methods = [m for m in METHODS if m in set(rows.method)]
    grid = rows.pivot_table(index="group", columns="method", values="rate", aggfunc="first").reindex(order)[methods]
    text = rows.assign(t=rows.flagged.astype(str) + "/" + rows.sessions.astype(str)).pivot_table(
        index="group", columns="method", values="t", aggfunc="first").reindex(order)[methods]
    fig, ax = plt.subplots(figsize=(7.0, 0.22 * len(order) + 1.3))
    image = ax.imshow(grid.to_numpy(float), cmap=BLUES, vmin=0, vmax=1, aspect="auto")
    for (i, j), value in np.ndenumerate(grid.to_numpy(float)):
        ax.text(j, i, text.iloc[i, j], ha="center", va="center", fontsize=6.5, color="white" if value > 0.6 else INK)
    ax.set_xticks(range(len(methods)), [_wrap(METHODS[m]) for m in methods], fontsize=7.5)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(order)), ["people" if g == "human" else g for g in order], fontsize=7)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02)
    bar.set_label("Sessions flagged (share). For people: false alarms", fontsize=7.5)
    bar.ax.tick_params(labelsize=7)
    title(fig, "Detection rate of each method for each model and setup")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_groups(table, labels):
    rows = table[(table.scheme == "all") & (table.who == "agents")].merge(
        labels.drop_duplicates("group")[["group", "model", "browser", "motion", "label"]], on="group")
    rows["setup"] = rows.apply(setup_name, axis=1)

    def share(method, setup):
        g = rows[(rows.method == method) & (rows.setup == setup)]
        return f"{int(g.flagged.sum())}/{int(g.sessions.sum())}"

    setups = sorted(set(rows.setup))
    traps = ", ".join(f"{s}: {share('traps', s)}" for s in setups)
    baseline = ", ".join(f"{s}: {share('webdriver', s)}" for s in setups)
    behavior = ", ".join(f"{s}: {share('behavior', s)}" for s in setups if s.endswith("human"))
    return ("Detection rate of each method for each model and setup (all sessions; fitted methods leave the session"
            f" out of the fit). Traps: {traps}. Baseline: {baseline}. Behavior with the `human` motion: {behavior}.")


def _who(setup):
    return "people" if setup == "people" else ("bot" if setup.startswith("bot") else "agents")


def fig_scores(pred, labels, method, path, xlabel):
    """The score of each session of one fitted method (scheme `all`) for each setup, with the threshold 0.5."""
    rows = pred[(pred.method == method) & (pred.scheme == "all") & pred.decided].copy()
    rows["setup"] = rows.apply(setup_name, axis=1)
    order = ["people"] + sorted(s for s in set(rows.setup) if s != "people")
    rng = np.random.default_rng(0)
    fig, ax = plt.subplots(figsize=(7.0, 0.32 * len(order) + 1.0))
    for i, setup in enumerate(order):
        g = rows[rows.setup == setup]
        who = _who(setup)
        y = i + rng.uniform(-0.15, 0.15, len(g))
        ax.scatter(g.score, y, s=22, color=WHO[who][1], edgecolor="white", linewidth=0.8, zorder=3)
    ax.axvline(0.5, color=MUTED, linestyle="--", linewidth=1)
    ax.annotate("threshold 0.5", (0.5, -0.6), xytext=(4, 0), textcoords="offset points", fontsize=7, color=MUTED,
                va="center")
    counts = rows.setup.value_counts()
    ax.set_yticks(range(len(order)), [f"{s} (n={counts[s]})" for s in order], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(-0.02, 1.02)
    ax.set_xlabel(xlabel)
    _style(ax)
    shown = [w for w in ("agents", "bot", "people") if any(_who(s) == w for s in order)]
    handles = [plt.Line2D([], [], marker="o", linestyle="", color=WHO[w][1], markeredgecolor="white", markersize=7)
               for w in shown]
    _side_legend(ax, handles, [WHO[w][0].split(" (")[0] for w in shown])
    title(fig, f"{METHODS[method]}: probability of an agent for each session and setup")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_scores(pred, method):
    rows = pred[(pred.method == method) & (pred.scheme == "all") & pred.decided]
    people = rows[rows.label == "human"]
    machines = rows[rows.label != "human"]
    top = people.loc[people.score.idxmax()]
    return (f"{METHODS[method]}: the probability of an agent for each session (all sessions, leave one out)."
            f" The highest score of a person is {top.score:.2f} (session `{top.session}`)."
            f" The lowest score of an agent or a bot is {machines.score.min():.2f}."
            + (f" Thus the two groups do not overlap, but the margin is only {margin:.2f}."
               if (margin := machines.score.min() - people.score.max()) > 0
               else f" Thus the two groups overlap by {-margin:.2f}."))


def fig_captcha(features, path):
    """The two strongest signals of the reverse CAPTCHA: the scroll of the terms box and the time to the answer."""
    rows = features.dropna(subset=["terms_scroll"])
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    for label, who in (("agent", "agents"), ("bot", "bot"), ("human", "people")):
        g = rows[rows.label == label]
        ax.scatter(g.terms_scroll, 10 ** g.answer_log10_s, s=22, color=WHO[who][1], edgecolor="white",
                   linewidth=0.8, label=f"{WHO[who][0].split(' (')[0]} (n={len(g)})", zorder=3)
    ax.set_yscale("log")
    ax.set_xlabel("Part of the terms box that the user scrolled (0 = not at all, 1 = to the end)")
    ax.set_ylabel("Time from the view of the check\nto the first answer (s, log scale)", fontsize=8)
    _style(ax)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    _side_legend(ax, *ax.get_legend_handles_labels())
    title(fig, "Reverse CAPTCHA: the scroll of the terms box and the time to the answer")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_captcha(features):
    rows = features.dropna(subset=["terms_scroll"])
    people, machines = rows[rows.label == "human"], rows[rows.label != "human"]
    return (f"Reverse CAPTCHA of each session that reached the checkout ({len(machines)} agent and bot sessions,"
            f" {len(people)} people). The largest scroll of an agent or a bot is {machines.terms_scroll.max():.2f};"
            f" the smallest scroll of a person is {people.terms_scroll.min():.2f}. People needed"
            f" {10 ** people.answer_log10_s.min():.0f} to {10 ** people.answer_log10_s.max():.0f} s.")


def fig_traps(hits, path):
    """The share of the sessions that touched each trap, over the sessions that showed the page of the trap."""
    columns = [c for c in hits.columns if "(" in c]
    pairs = hits[columns].map(lambda v: tuple(int(x) for x in v.split("/")))
    share = pairs.map(lambda p: p[0] / p[1] if p[1] else np.nan).to_numpy(float)
    fig, ax = plt.subplots(figsize=(7.0, 0.3 * len(hits) + 1.6))
    image = ax.imshow(share, cmap=BLUES, vmin=0, vmax=1, aspect="auto")
    for (i, j), value in np.ndenumerate(share):
        ax.text(j, i, hits[columns].iloc[i, j], ha="center", va="center", fontsize=6.5,
                color="white" if value > 0.6 else INK)
    ax.set_xticks(range(len(columns)), [c.replace("-", "-\n", 1).replace(" (", "\n(") for c in columns], fontsize=6.5)
    ax.xaxis.tick_top()
    names = ["people" if w == "human" else w for w in hits.who]
    ax.set_yticks(range(len(hits)), [f"{w} (n={n})" for w, n in zip(names, hits.sessions)], fontsize=7)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02)
    bar.set_label("Sessions that touched the trap /\nsessions that showed its page", fontsize=7.5)
    bar.ax.tick_params(labelsize=7)
    title(fig, "Traps touched by each model and by the people")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_traps(hits):
    people = hits[hits.who == "human"]
    models = hits[hits.who != "human"]
    never = ", ".join(models[models["any trap"] == 0].who) or "none"
    best = models.loc[models["any trap"].idxmax()]
    columns = [c for c in hits.columns if "(" in c]
    unused = [c.split(" ")[0] for c in columns if hits[c].str.split("/").str[0].astype(int).sum() == 0]
    return (f"Traps touched by each model (all sessions). No session of these models touched a trap: {never}."
            f" {best.who} touched a trap in {best['any trap']}/{best.sessions} runs."
            f" People: {int(people['any trap'].sum())}/{int(people.sessions.sum())}."
            f" No session touched: {', '.join(unused) or 'none'}.")


# The kinds of user in the figures of the setups and the summary. Colors checked for color vision deficiency.
KINDS = {"people": ("People", "#f47230"), "bot": ("Scripted bot", "#00b894"), "claude": ("Claude models", "#1757ac"),
         "small": ("Small models", "#84b9f3")}
SETUPS = {"plain/direct": "plain browser,\ndirect motion", "hidden/direct": "hidden browser,\ndirect motion",
          "hidden/human": "hidden browser,\nhuman motion"}


def _lower(name):
    """The name inside a sentence. A product name keeps its capital letter."""
    return name if name.startswith("Claude") else name.lower()


def _kinds(pred):
    """The rows of the scheme `all`, with the kind of user and the setup (browser/motion) of each session."""
    rows = pred[pred.scheme == "all"].copy()
    rows["kind"] = np.select([rows.label == "human", rows.label == "bot",
                              rows.model.fillna("").str.startswith("anthropic/")], ["people", "bot", "claude"], "small")
    rows["setup"] = rows.browser + "/" + rows.motion
    return rows


def _count(rows):
    return int(rows.flag.sum()), len(rows)


def _people_text(rows, methods):
    """The false alarms of the people in the methods: one value if all methods agree."""
    texts = {f"{k}/{n}" for k, n in (_count(rows[(rows.kind == "people") & (rows.method == m)]) for m in methods)}
    return f"{texts.pop()} false alarms in each method" if len(texts) == 1 else "false alarms in " + ", ".join(
        f"{METHODS[m]}: {k}/{n}" for m in methods for k, n in [_count(rows[(rows.kind == "people") & (rows.method == m)])])


def fig_setups(pred, path):
    """For each method: the flagged sessions of the bot, the Claude models and the small models in each setup."""
    rows = _kinds(pred)
    methods = [m for m in ["webdriver", "traps", "captcha", "behavior", "behavior: rhythm"] if m in set(rows.method)]
    kinds = ["bot", "claude", "small"]
    fig, axes = plt.subplots(1, len(methods), figsize=(13, 3.4), sharey=True)
    h = 0.26
    for ax, method in zip(axes, methods):
        for i, setup in enumerate(SETUPS):
            for j, kind in enumerate(kinds):
                k, n = _count(rows[(rows.method == method) & (rows.kind == kind) & (rows.setup == setup)])
                share = 100 * k / n if n else 0
                y = i + (j - 1) * h
                # A zero bar keeps a thin stub, so that the reader sees the zero.
                ax.barh(y, max(share, 0.6), h * 0.92, color=KINDS[kind][1], edgecolor="white", linewidth=1)
                ax.annotate(f"{k}/{n}", (share, y), xytext=(3, 0), textcoords="offset points", va="center",
                            fontsize=6.5, color=INK)
        ax.set_title(METHODS[method], fontsize=9, color=INK)
        ax.set_xlim(0, 125)
        ax.set_xticks([0, 50, 100])
        _style(ax)
    axes[0].set_yticks(range(len(SETUPS)), list(SETUPS.values()), fontsize=8)
    axes[0].invert_yaxis()
    fig.supxlabel("Sessions flagged as an agent (%)", fontsize=9)
    _side_legend(axes[-1], [plt.Rectangle((0, 0), 1, 1, color=KINDS[k][1]) for k in kinds], [KINDS[k][0] for k in kinds])
    fig.suptitle(f"Each setup of the browser: which method still finds the agent? (people: {_people_text(rows, methods)})",
                 fontsize=10, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_setups(pred):
    rows = _kinds(pred)
    methods = [m for m in ["webdriver", "traps", "captcha", "behavior", "behavior: rhythm"] if m in set(rows.method)]

    def part(method):
        groups = []
        for kind in ["bot", "claude", "small"]:
            values = [_count(rows[(rows.method == method) & (rows.kind == kind) & (rows.setup == s)]) for s in SETUPS]
            groups.append(f"{_lower(KINDS[kind][0])} " + ", ".join(f"{k}/{n}" for k, n in values))
        return f"{METHODS[method]}: " + "; ".join(groups) + "."

    return ("Detection rate of each method in each setup, in the order plain/direct, hidden/direct, hidden/human"
            f" (all sessions; fitted methods leave the session out of the fit). People: {_people_text(rows, methods)}. "
            + " ".join(part(m) for m in methods))


def fig_summary(pred, path):
    """The summary: the webdriver check against the three layers together, for each kind of user."""
    rows = _kinds(pred)
    pair = {"webdriver": ("Baseline (webdriver), the usual check", "#c7c7c7"),
            "any layer": ("Any of the 3 layers", "#1757ac")}
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    w = 0.36
    for i, kind in enumerate(KINDS):
        for j, (method, (_, color)) in enumerate(pair.items()):
            k, n = _count(rows[(rows.method == method) & (rows.kind == kind)])
            share = 100 * k / n if n else 0
            x = i + (j - 0.5) * w
            ax.bar(x, max(share, 0.8), w * 0.92, color=color, edgecolor="white", linewidth=1)
            ax.annotate(f"{k}/{n}", (x, share), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                        fontsize=7.5, color=INK)
    ax.set_xticks(range(len(KINDS)), [f"{name}\n(false alarms)" if kind == "people" else name
                                      for kind, (name, _) in KINDS.items()], fontsize=9)
    ax.set_ylim(0, 115)
    ax.set_ylabel("Sessions flagged as an agent (%)")
    _style(ax)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    _side_legend(ax, [plt.Rectangle((0, 0), 1, 1, color=c) for _, c in pair.values()], [t for t, _ in pair.values()])
    agents = rows[rows.label == "agent"]
    (kb, n), (ka, _) = _count(agents[agents.method == "webdriver"]), _count(agents[agents.method == "any layer"])
    fp, people = _count(rows[(rows.kind == "people") & (rows.method == "any layer")])
    fig.suptitle(f"The webdriver check flags {kb}/{n} LLM agent sessions; the three layers flag {ka}/{n},"
                 f" with {fp}/{people} false alarms", fontsize=10, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_summary(pred):
    rows = _kinds(pred)

    def text(method):
        return ", ".join(f"{_lower(KINDS[k][0])} {a}/{b}" for k in KINDS
                         for a, b in [_count(rows[(rows.method == method) & (rows.kind == k)])])

    return ("Summary of the study (all sessions; fitted methods leave the session out of the fit). The webdriver check:"
            f" {text('webdriver')}. Any of the 3 layers (traps, reverse CAPTCHA, behavior): {text('any layer')}."
            " For people, a flag is a false alarm.")


def markdown(table, digits=2):
    """A small Markdown table, without an extra package."""
    table = table.copy()
    for c in table.columns:
        if table[c].dtype.kind == "f":
            table[c] = table[c].map(lambda v: "" if pd.isna(v) else f"{v:.{digits}f}")
    head = "| " + " | ".join(map(str, table.columns)) + " |"
    rule = "|" + "---|" * len(table.columns)
    body = ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |" for row in table.itertuples(index=False)]
    return "\n".join([head, rule, *body])


def rate_text(rates, scheme):
    rows = rates[rates.scheme == scheme].copy()
    rows["value"] = rows.apply(lambda r: f"{r.flagged}/{r.sessions} = {r.rate:.0%} [{r.low:.0%}, {r.high:.0%}]", axis=1)
    table = rows.pivot_table(index="method", columns="who", values="value", aggfunc="first")
    table = table.reindex([m for m in METHODS if m in table.index])[[w for w in WHO if w in table.columns]]
    table.index = [METHODS[m] for m in table.index]
    table.columns = [WHO[w][0] for w in table.columns]
    return table.rename_axis("Method").reset_index()


def _share(rows):
    return f"{int(rows.flag.sum())}/{len(rows)}"


def ablation_table(pred):
    """For each group of behavior features: the flagged people, agents, agents with the `human` motion and bot runs."""
    rows = pred[pred.method.isin(ABLATION) & (pred.scheme == "all")]
    out = []
    for method in ABLATION:
        g = rows[rows.method == method]
        out.append({"features": method, "people (false alarms)": _share(g[g.label == "human"]),
                    "agents": _share(g[g.label == "agent"]),
                    "agents, human motion": _share(g[(g.label == "agent") & (g.motion == "human")]),
                    "bot": _share(g[g.label == "bot"])})
    return pd.DataFrame(out)


def caption_ablation(pred):
    t = ablation_table(pred).set_index("features")
    rhythm, mouse = t.loc["behavior: rhythm"], t.loc["behavior: mouse"]
    text = (f"The rhythm alone (pauses between actions and idle time) flags {rhythm['agents']} agent sessions and"
            f" {rhythm['bot']} bot runs, with {rhythm['people (false alarms)']} false alarms. The mouse features alone"
            f" flag {mouse['agents']} agent sessions and {mouse['bot']} bot runs.")

    def rate(value):
        k, n = map(int, value.split("/"))
        return k / n if n else np.nan

    # A conclusion only if the numbers support it. Else the caption gives only the numbers.
    if rate(rhythm["agents"]) >= 0.5 and rate(rhythm["bot"]) <= 0.2:
        text += " Thus the rhythm is a sign of the model, not of the automation."
    if rate(mouse["agents"]) >= 0.9 and rate(mouse["bot"]) >= 0.9:
        text += " The mouse features find any script, with or without a model."
    return text


def write(out, labels, pred, rates, group_rates, hits, features, weights, people, missed):
    """Write the figures and `report.md`: the tables and the captions of this run, for the appendix."""
    figures = {
        "fig_summary.png": (lambda p: fig_summary(pred, p), caption_summary(pred)),
        "fig_rates.png": (lambda p: fig_rates(rates, p), caption_rates(rates)),
        "fig_groups.png": (lambda p: fig_groups(group_rates, labels, p), caption_groups(group_rates, labels)),
        "fig_setups.png": (lambda p: fig_setups(pred, p), caption_setups(pred)),
        "fig_behavior.png": (lambda p: fig_scores(pred, labels, "behavior", p, "Probability of an agent from the behavioral detector"),
                             caption_scores(pred, "behavior")),
        "fig_captcha.png": (lambda p: fig_captcha(features["captcha"], p), caption_captcha(features["captcha"])),
        "fig_traps.png": (lambda p: fig_traps(hits, p), caption_traps(hits)),
    }
    for name, (draw, _) in figures.items():
        draw(out / name)

    counts = labels.assign(who=labels.label.map({"human": "people", "agent": "agents", "bot": "bot"}))
    counts = counts.pivot_table(index="who", columns="part", values="session", aggfunc="count", fill_value=0)
    lines = [
        "# Results of wad-031: detection of the agent from the logs",
        "",
        "`python -m src.detection` writes this file. Do not edit it: a new run replaces it."
        " The methods are in `docs/detection.md`.",
        "",
        "## Sessions",
        "",
        markdown(counts.reset_index()),
        "",
        "## Rates on the test part (main result)",
        "",
        "Each cell: flagged / sessions = rate [95% Clopper-Pearson interval].",
        "",
        markdown(rate_text(rates, "test")),
        "",
        "## Rates on all sessions (fitted methods: leave one out)",
        "",
        markdown(rate_text(rates, "all")),
        "",
    ]
    for name, (_, caption) in figures.items():
        lines += [f"![{name}]({name})", "", f"**{name}.** {caption}", ""]
    lines += [
        "## Ablation of the behavioral detector",
        "",
        "Each row fits the same model on one group of features only (`BEHAVIOR_GROUPS` in `src/detection/detectors.py`)."
        " Scheme `all`.",
        "",
        markdown(ablation_table(pred)),
        "",
        caption_ablation(pred),
        "",
        "## False alarms: each person",
        "",
        "Scheme `all`. A flag `True` is a false alarm. The score of a fitted method is the probability of an agent.",
        "",
        markdown(people),
        "",
        "## Missed sessions of agents and the bot",
        "",
        "Scheme `all`. `no_decision`: the session had no data for the method (for example, no reverse CAPTCHA).",
        "",
        markdown(missed.drop(columns="sessions")),
        "",
        "## Traps of each model",
        "",
        "Sessions that touched the trap / sessions that showed the page of the trap. The second number is often lower"
        " than the number of sessions: a session that stopped before a page never showed the traps of this page.",
        "",
        markdown(hits),
        "",
        "## Weights of the fitted methods",
        "",
        "Logistic regression on standard-scaled features, fitted on the design part. A positive weight points to an agent.",
        "",
        markdown(weights),
        "",
    ]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return {name: caption for name, (_, caption) in figures.items()}
