"""wad-022: do the fitted detectors find a model that was not in their fit?

See "Transfer to new models" in docs/detection.md.

The main measurement (evaluate.py) fits each detector on sessions of all 8 models. Thus each tested model was seen in
the fit. Here each scheme keeps some models out of the fit and measures the detectors only on them:

- `unseen model`: fit on the people and 7 models, measure on the 8th model.
- `other family`: fit on the people and the Claude models, measure on the small models, and the reverse.
- `one model`: fit on the people and one model, measure on each model.
- `count`: fit on the people and each set of 1 to 7 models, measure on the models outside the set.

The people are always in the fit, because a site has data of its own users. To measure a false alarm, each person is
scored by a fit without this person. The reference scheme `seen` is the scheme `all` of evaluate.py.
"""

from itertools import combinations

import numpy as np
import pandas as pd

from src.detection import detectors
from src.detection.evaluate import _target, clopper_pearson
from src.detection.report import BLUES, GRID, INK, METHODS, MUTED, _side_legend, _style, _wrap, markdown

import matplotlib.pyplot as plt  # noqa: E402  (report.py selects the Agg backend)

SCHEMES = {
    "seen": "the model of the session is in the fit (only the session is left out)",
    "unseen model": "fit on the people and the other 7 models",
    "other family": "fit on the people and the models of the other family",
    "one model": "fit on the people and one other model",
}
# The schemes are ordered from the most to the least data in the fit: one hue, dark to light (an ordinal ramp,
# checked with the validator of the palette). The marker shape repeats the scheme for readers without color.
SCHEME_STYLE = {"seen": ("#0e3d7e", "o"), "unseen model": ("#2370cd", "s"), "other family": ("#519ced", "^"),
                "one model": ("#84b9f3", "D")}
SCHEME_NAMES = {"seen": "Model seen in the fit", "unseen model": "Model not in the fit\n(fit on the other 7)",
                "other family": "Family not in the fit\n(fit on the other family)",
                "one model": "Fit on one other model\n(7 fits, pooled)"}
SCHEME_COLUMNS = {"seen": "Seen\nin the fit", "unseen model": "Not in the fit\n(other 7)",
                  "other family": "Family not\nin the fit", "one model": "Each other model\nalone (7 fits)"}
FAMILIES = {"claude": "Claude models", "small": "Small models"}
FITTED = ["behavior", "behavior: mouse", "behavior: keys", "behavior: rhythm", "behavior: scroll", "captcha"]
COUNT_METHODS = ["behavior", "behavior: rhythm", "captcha"]
PEOPLE = "people (false alarms)"


def method_name(method):
    """The name of a method in a table. An ablation group is "Behavior: <group> only"."""
    return METHODS.get(method) or f"{method[0].upper()}{method[1:]} only"


def short(model):
    return model.split("/")[-1]


def family(model):
    return "claude" if model.startswith("anthropic/") else "small"


def fitted_methods():
    return [detectors.Behavior(), *(detectors.Behavior(g) for g in detectors.BEHAVIOR_GROUPS), detectors.Captcha()]


def _groups(labels):
    known = labels[labels.label.isin(["human", "agent"])]
    people = known[known.label == "human"].session.tolist()
    agents = known[known.label == "agent"].assign(m=lambda d: d.model.map(short), f=lambda d: d.model.map(family))
    models = sorted(agents.m.unique(), key=lambda m: (not m.startswith("claude"), m))
    return people, agents, models


def model_order(labels):
    return _groups(labels)[2]


def _without(codes, out):
    out = set(out)
    return [c for c in codes if c not in out]


def folds(labels):
    """Each fold: (scheme, name of the fit, codes of the fit, codes to score).

    A code is scored only by a fit without it.
    """
    people, agents, models = _groups(labels)
    for m in models:
        fit = people + agents[agents.m != m].session.tolist()
        yield "unseen model", m, fit, agents[agents.m == m].session.tolist()
        for p in people:
            yield "unseen model", m, _without(fit, [p]), [p]
    for f in FAMILIES:
        fit = people + agents[agents.f == f].session.tolist()
        yield "other family", f, fit, agents[agents.f != f].session.tolist()
        for p in people:
            yield "other family", f, _without(fit, [p]), [p]
    for m in models:
        own = agents[agents.m == m].session.tolist()
        fit = people + own
        yield "one model", m, fit, agents[agents.m != m].session.tolist()
        for code in own + people:
            yield "one model", m, _without(fit, [code]), [code]


def _fit(det, sessions, fit, target):
    """Fit the detector. False if the fit has no session of one class with data for the method."""
    y = [target[c] for c in fit]
    if len({t for c, t in zip(fit, y) if det.features_of(sessions[c]) is not None}) < 2:
        return False
    det.fit([sessions[c] for c in fit], y)
    return True


def predict(sessions, labels, pred):
    """One row for each session, method, scheme and fit.

    `pred` gives the scheme `seen` (the scheme `all` of evaluate.py).
    """
    target = dict(zip(labels.session, _target(labels)))
    rows = []
    all_folds = list(folds(labels))
    for det in fitted_methods():
        for scheme, fit_name, fit, score in all_folds:
            if not _fit(det, sessions, fit, target):
                continue
            for code in score:
                r = det(sessions[code])
                rows.append({"session": code, "method": det.name, "scheme": scheme, "fit": fit_name,
                             "score": r.score, "flag": r.flag, "decided": r.decided})
    seen = pred[(pred.scheme == "all") & pred.label.isin(["human", "agent"])
                & pred.method.isin(FITTED + ["webdriver", "traps"])]
    seen = seen[["session", "method", "score", "flag", "decided"]].assign(scheme="seen", fit="all")
    out = _any_layer(pd.concat([pd.DataFrame(rows), seen], ignore_index=True), pred)
    out = out.merge(labels[["session", "label", "model", "browser", "motion"]], on="session")
    out["test"] = np.where(out.label == "human", "people", out.model.fillna("").map(short))
    return out


def _any_layer(out, pred):
    """`any layer` of each fit: the traps (no fit), the reverse CAPTCHA or the behavior of this fit flag the session."""
    traps = pred[(pred.method == "traps") & (pred.scheme == "all")].set_index("session").flag
    keys = ["session", "scheme", "fit"]
    parts = out[out.method.isin(["captcha", "behavior"])]
    joined = parts.groupby(keys).agg(flag=("flag", "any")).reset_index()
    joined["flag"] = joined.flag | joined.session.map(traps).fillna(False).astype(bool)
    joined = joined.merge(parts[parts.method == "behavior"][keys], on=keys)   # each fit has the behavior
    return pd.concat([out, joined.assign(method="any layer", decided=True, score=np.nan)], ignore_index=True)


def by_count(sessions, labels):
    """For each set of 1 to 7 models: fit on the people and the set, measure on the agents of the other models.

    The false alarms of each set come from fits without the scored person.
    """
    target = dict(zip(labels.session, _target(labels)))
    people, agents, models = _groups(labels)
    rows = []
    for det in (d for d in fitted_methods() if d.name in COUNT_METHODS):
        for k in range(1, len(models)):
            for subset in combinations(models, k):
                fit = people + agents[agents.m.isin(subset)].session.tolist()
                if not _fit(det, sessions, fit, target):
                    continue
                results = [det(sessions[c]) for c in agents[~agents.m.isin(subset)].session]
                false_alarms = 0
                for p in people:
                    if _fit(det, sessions, _without(fit, [p]), target):
                        false_alarms += det(sessions[p]).flag
                rows.append({"method": det.name, "models": k, "fit": ";".join(subset),
                             "flagged": sum(r.flag for r in results), "decided": sum(r.decided for r in results),
                             "sessions": len(results), "people_flagged": false_alarms, "people": len(people)})
    count = pd.DataFrame(rows)
    count["rate_decided"] = count.flagged / count.decided
    count["fpr"] = count.people_flagged / count.people
    return count


def rate_table(tp):
    """The rates for each method, scheme, fit and tested model. `rate` counts all sessions, as rates.csv does.

    `rate_decided` counts only the sessions with data for the method (for the reverse CAPTCHA: the sessions that
    reached the check). The 95% interval is for `rate_decided`.
    """
    rows = []
    for (method, scheme, fit, test), g in tp.groupby(["method", "scheme", "fit", "test"], sort=False):
        k, n, d = int(g.flag.sum()), len(g), int(g.decided.sum())
        low, high = clopper_pearson(k, d)
        rows.append({"method": method, "scheme": scheme, "fit": fit, "test": test, "flagged": k, "decided": d,
                     "sessions": n, "rate": k / n, "rate_decided": k / d if d else np.nan, "low": low, "high": high})
    return pd.DataFrame(rows)


def scheme_cell(tp, method, scheme, test):
    """(flagged, decided) of the tested model in the scheme. People: the people flagged by at least one fit."""
    g = tp[(tp.method == method) & (tp.scheme == scheme) & (tp.test == test)]
    if test != "people" and scheme == "one model":
        g = g[g.fit != test]             # the fit on the tested model itself is the matrix diagonal, not a transfer
    if test == "people":
        g = g[g.decided].groupby("session").flag.any().reset_index().assign(decided=True)
    return int(g.flag.sum()), int(g.decided.sum())


def scheme_table(tp, labels, method):
    """For one method: the flagged / decided sessions of each tested model and the people in each scheme."""
    out = []
    for test in model_order(labels) + ["people"]:
        row = {"tested": PEOPLE if test == "people" else test}
        for scheme in SCHEMES:
            k, d = scheme_cell(tp, method, scheme, test)
            row[scheme] = f"{k}/{d}" if d else ""
        out.append(row)
    return pd.DataFrame(out)


def matrix_table(rates, labels, method):
    """Fit on one model (rows) and measure on each model and the people (columns): flagged / decided."""
    rows = rates[(rates.method == method) & (rates.scheme == "one model")]
    cols = model_order(labels) + ["people"]
    table = rows.assign(v=rows.flagged.astype(str) + "/" + rows.decided.astype(str)).pivot_table(
        index="fit", columns="test", values="v", aggfunc="first").reindex(index=model_order(labels), columns=cols)
    return table.rename(columns={"people": PEOPLE}).rename_axis("fit on").reset_index()


def count_table(count):
    """For each method and number of models in the fit: the detection rate of the other models over all sets."""
    out = []
    for (method, k), g in count.groupby(["method", "models"], sort=False):
        out.append({"method": method_name(method), "models in the fit": k, "sets": len(g),
                    "median TPR": g.rate_decided.median(), "lowest TPR": g.rate_decided.min(),
                    "sets with a false alarm": f"{int((g.people_flagged > 0).sum())}/{len(g)}",
                    "mean FPR": g.fpr.mean()})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- figures


def _name(model, width=11):
    """A model name on some lines, broken only after a hyphen."""
    lines = [""]
    for part in model.split("-"):
        if lines[-1] and len(lines[-1]) + 1 + len(part) > width:
            lines[-1] += "-"
            lines.append(part)
        else:
            lines[-1] += ("-" if lines[-1] else "") + part
    return "\n".join(lines)


def _share(k, d):
    return k / d if d else np.nan


def _heat(ax, values, texts, columns, rows, people_col=None):
    """A heat map of shares with the count in each cell. A white line separates the column of the people."""
    ax.imshow(values, cmap=BLUES, vmin=0, vmax=1, aspect="auto")
    for (i, j), value in np.ndenumerate(values):
        if texts[i][j]:
            ax.text(j, i, texts[i][j], ha="center", va="center", fontsize=6.5,
                    color="white" if value > 0.6 else INK)
    ax.set_xticks(range(len(columns)), columns, fontsize=7)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(rows)), rows, fontsize=7)
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    if people_col is not None:
        ax.axvline(people_col - 0.5, color="white", linewidth=4)


def _row_names(labels):
    return model_order(labels) + [PEOPLE]


def _colorbar(fig, axes, image_ax):
    bar = fig.colorbar(image_ax.images[0], ax=axes, fraction=0.03, pad=0.02)
    bar.set_label("Share of sessions flagged as an agent\n(agents: detection rate; people: false alarms)", fontsize=7.5)
    bar.ax.tick_params(labelsize=7)


def fig_schemes(tp, labels, path):
    """For each method: the detection rate of each model in each scheme, from the most to the least data in the fit."""
    methods = ["behavior", "captcha", "any layer"]
    tests = model_order(labels) + ["people"]
    fig, axes = plt.subplots(1, len(methods), figsize=(12, 0.32 * len(tests) + 2.2), sharey=True, layout="constrained")
    for ax, method in zip(axes, methods):
        cells = [[scheme_cell(tp, method, s, t) for s in SCHEMES] for t in tests]
        values = np.array([[_share(k, d) for k, d in row] for row in cells])
        texts = [[f"{k}/{d}" if d else "no data" for k, d in row] for row in cells]
        _heat(ax, values, texts, [SCHEME_COLUMNS[s] for s in SCHEMES], _row_names(labels))
        ax.axhline(len(tests) - 1.5, color="white", linewidth=4)
        ax.set_title(METHODS[method], fontsize=9.5, color=INK, fontweight="bold")
    _colorbar(fig, list(axes), axes[0])
    fig.suptitle("Does a detector find a model that was not in its fit? Less data in the fit from left to right"
                 " (cell: flagged / sessions with data)", fontsize=10, x=0.01, ha="left")
    fig.text(0.01, -0.01, "Columns: seen = only the session is left out of the fit; not in the fit = fit on the"
             " people and the other 7 models; family not in the fit = fit on the people and the other family"
             " (Claude or small models);\neach other model alone = 7 separate fits, each on the people and one"
             " other model, added together (each fit: fig_transfer_matrix.png). People: a person flagged by at"
             " least one fit of the scheme.\nReverse CAPTCHA: only the runs that pressed \"Place order\" have data"
             " (84 of 120 agent runs); the other runs ended before they pressed it.", fontsize=7, color=MUTED, va="top")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_schemes(tp, labels):
    def total(method, scheme):
        cells = [scheme_cell(tp, method, scheme, t) for t in model_order(labels)]
        return sum(k for k, _ in cells), sum(d for _, d in cells)

    def text(method):
        parts = [f"{s} {k}/{d}" for s in SCHEMES for k, d in [total(method, s)]]
        people = [f"{s} {k}/{d}" for s in SCHEMES for k, d in [scheme_cell(tp, method, s, "people")]]
        return f"{METHODS[method]}: agents " + ", ".join(parts) + "; people " + ", ".join(people) + "."

    b_seen, b_unseen = total("behavior", "seen"), total("behavior", "unseen model")
    c_one = total("captcha", "one model")
    text_all = " ".join(text(m) for m in ["behavior", "captcha", "any layer"])
    out = ("Detection rate of each model in four schemes, from the most to the least data in the fit (scheme `one"
           " model` pools the 7 fits on the other models; people: the people flagged by at least one fit of the"
           " scheme). " + text_all)
    # A conclusion only if the numbers support it.
    if _share(*b_unseen) >= _share(*b_seen) - 0.02:
        out += (" Thus a model outside the fit is found as well as a model in the fit, when the fit has the other 7"
                " models.")
    if _share(*c_one) < _share(*total("captcha", "unseen model")) - 0.1:
        out += " A fit on one model is not sufficient for the reverse CAPTCHA."
    return out


def fig_matrix(rates, labels, path):
    """Fit on one model (rows), measure on each model (columns) and on the people (last column)."""
    methods = ["behavior", "captcha"]
    models = model_order(labels)
    fig, axes = plt.subplots(1, len(methods), figsize=(13, 0.36 * len(models) + 2.8), sharey=True,
                             layout="constrained")
    for ax, method in zip(axes, methods):
        rows = rates[(rates.method == method) & (rates.scheme == "one model")].set_index(["fit", "test"])
        cells = [[(int(rows.loc[(f, t)].flagged), int(rows.loc[(f, t)].decided)) if (f, t) in rows.index else (0, 0)
                  for t in models + ["people"]] for f in models]
        values = np.array([[_share(k, d) for k, d in row] for row in cells])
        texts = [[f"{k}/{d}" if d else "no data" for k, d in row] for row in cells]
        _heat(ax, values, texts, [_name(m) for m in models] + ["people\n(false\nalarms)"], models,
              people_col=len(models))
        for i in range(len(models)):        # the diagonal: the fit and the test on the same model
            ax.add_patch(plt.Rectangle((i - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=INK, linewidth=1.2))
        ax.set_title(METHODS[method], fontsize=9.5, color=INK, fontweight="bold")
        ax.set_xlabel("Model of the measured sessions", fontsize=8, color=INK)
    axes[0].set_ylabel("The only model in the fit (with the people)", fontsize=8, color=INK)
    _colorbar(fig, list(axes), axes[0])
    handle = plt.Rectangle((0, 0), 1, 1, fill=False, edgecolor=INK, linewidth=1.2)
    fig.legend([handle], ["Same model in the fit and the test (the measured session is left out of the fit)"],
               loc="outside lower right", fontsize=7.5, frameon=False)
    fig.suptitle("Fit on one model: which other models does the detector find? (cell: flagged / sessions with data)",
                 fontsize=10, x=0.01, ha="left")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_matrix(rates, labels):
    def off(method):
        rows = rates[(rates.method == method) & (rates.scheme == "one model") & (rates.test != "people")
                     & (rates.fit != rates.test)]
        worst = rows.groupby("fit")[["flagged", "decided"]].sum()
        worst = worst.assign(r=worst.flagged / worst.decided).sort_values("r")
        cells = rows.assign(r=rows.rate_decided).sort_values("r")
        low = cells.iloc[0]
        return worst, low

    out = ["Detection rate when the fit has the people and one model only."]
    for method in ["behavior", "captcha"]:
        if not ((rates.method == method) & (rates.scheme == "one model")).any():
            continue
        worst, low = off(method)
        people = rates[(rates.method == method) & (rates.scheme == "one model") & (rates.test == "people")]
        fp = ", ".join(f"{r.fit} {r.flagged}/{r.decided}" for r in people.itertuples() if r.flagged) or "none"
        out.append(f"{METHODS[method]}: the weakest fit is on {worst.index[0]}"
                   f" ({int(worst.iloc[0].flagged)}/{int(worst.iloc[0].decided)} sessions of the other models);"
                   f" the lowest cell is {low.fit} -> {low.test} ({low.flagged}/{low.decided})."
                   f" Fits with a false alarm: {fp}.")
    return " ".join(out)


def fig_scores(tp, labels, path):
    """The score of each session in each scheme, with the threshold 0.5: how far from the threshold is each model?"""
    methods = ["behavior", "captcha"]
    tests = model_order(labels) + ["people"]
    rng = np.random.default_rng(0)
    n_s = len(SCHEMES)
    fig, axes = plt.subplots(1, len(methods), figsize=(12, 0.62 * len(tests) + 1.4), sharey=True)
    for ax, method in zip(axes, methods):
        rows = tp[(tp.method == method) & tp.decided & tp.scheme.isin(SCHEMES)]
        rows = rows[~((rows.scheme == "one model") & (rows.fit == rows.test))]
        for i, test in enumerate(tests):
            for j, (scheme, (color, marker)) in enumerate(SCHEME_STYLE.items()):
                g = rows[(rows.test == test) & (rows.scheme == scheme)]
                y = i + (j - (n_s - 1) / 2) * 0.2 + rng.uniform(-0.05, 0.05, len(g))
                ax.scatter(g.score, y, s=12, color=color, marker=marker, edgecolor="white", linewidth=0.4, zorder=3)
        ax.axvline(0.5, color=MUTED, linestyle="--", linewidth=1)
        ax.axhline(len(tests) - 1.5, color=GRID, linewidth=1)
        ax.set_title(METHODS[method], fontsize=9, color=INK)
        ax.set_xlim(-0.02, 1.02)
        ax.set_xlabel("Probability of an agent (decision: agent at 0.5 or more)", fontsize=8)
        _style(ax)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(tests)), _row_names(labels), fontsize=7.5)
    axes[0].invert_yaxis()
    handles = [plt.Line2D([], [], marker=m, linestyle="", color=c, markeredgecolor="white", markersize=7)
               for c, m in SCHEME_STYLE.values()]
    _side_legend(axes[-1], handles, list(SCHEME_NAMES.values()))
    fig.suptitle("Score of each session: the margin to the threshold gets smaller with less data in the fit",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_scores(tp):
    out = ["Score of each session in each scheme (the dashed line is the threshold 0.5)."]
    for method in ["behavior", "captcha"]:
        rows = tp[(tp.method == method) & tp.decided & tp.scheme.isin(SCHEMES)]
        rows = rows[~((rows.scheme == "one model") & (rows.fit == rows.test))]
        parts = []
        for scheme in SCHEMES:
            g = rows[rows.scheme == scheme]
            parts.append(f"{scheme}: lowest agent {g[g.label == 'agent'].score.min():.2f},"
                         f" highest person {g[g.label == 'human'].score.max():.2f}")
        out.append(f"{METHODS[method]}: " + "; ".join(parts) + ".")
    return " ".join(out)


def fig_count(count, path):
    """The detection rate of the models outside the fit against the number of models in the fit."""
    methods = [m for m in COUNT_METHODS if m in set(count.method)]
    fig, axes = plt.subplots(1, len(methods), figsize=(12, 3.4), sharey=True)
    rng = np.random.default_rng(0)
    agent_color, people_color = "#257de0", "#f47230"
    for ax, method in zip(axes, methods):
        g = count[count.method == method]
        x = g.models + rng.uniform(-0.18, 0.18, len(g))
        ax.scatter(x, 100 * g.rate_decided, s=9, color="#84b9f3", edgecolor="white", linewidth=0.3, zorder=2)
        med = g.groupby("models").rate_decided.median()
        low = g.groupby("models").rate_decided.min()
        fpr = g.groupby("models").fpr.mean()
        ax.plot(med.index, 100 * med, color=agent_color, linewidth=2, marker="o", markersize=6, zorder=3)
        ax.plot(low.index, 100 * low, color=agent_color, linewidth=1, linestyle=":", zorder=3)
        ax.plot(fpr.index, 100 * fpr, color=people_color, linewidth=2, marker="s", markersize=5, zorder=3)
        for k in (med.index[0], med.index[-1]):
            ax.annotate(f"{100 * med[k]:.0f}%", (k, 100 * med[k]), xytext=(0, -14), textcoords="offset points",
                        fontsize=7.5, color=INK, ha="center")
        if med.iloc[0] - low.iloc[0] > 0.1:      # a label of the lowest set only if it does not touch the median
            ax.annotate(f"{100 * low.iloc[0]:.0f}%", (low.index[0], 100 * low.iloc[0]), xytext=(7, -3),
                        textcoords="offset points", fontsize=7, color=MUTED, ha="left")
        ax.set_title(METHODS[method], fontsize=9, color=INK)
        ax.set_xticks(sorted(g.models.unique()))
        ax.set_ylim(-3, 108)
        _style(ax)
        ax.grid(axis="x", visible=False)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
    axes[0].set_ylabel("Sessions flagged (%)", fontsize=8)
    fig.supxlabel("Number of models in the fit (with the 12 people); each dot is one set of models", fontsize=8.5)
    handles = [plt.Line2D([], [], marker="o", linestyle="", color="#84b9f3", markersize=5),
               plt.Line2D([], [], marker="o", color=agent_color, linewidth=2, markersize=6),
               plt.Line2D([], [], color=agent_color, linewidth=1, linestyle=":"),
               plt.Line2D([], [], marker="s", color=people_color, linewidth=2, markersize=5)]
    _side_legend(axes[-1], handles, ["Agents of the models outside\nthe fit, one set (TPR)", "Median over the sets",
                                     "Lowest set", "People (FPR),\nmean over the sets"])
    fig.suptitle("More models in the fit: the detector finds more of the models that it did not see",
                 fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_count(count):
    out = ["Detection rate of the agents of the models outside the fit, for each set of 1 to 7 models in the fit"
           " (the reverse CAPTCHA: only the sessions that reached the check)."]
    for method in [m for m in COUNT_METHODS if m in set(count.method)]:
        g = count[count.method == method]
        first, last = g[g.models == g.models.min()], g[g.models == g.models.max()]
        out.append(f"{METHODS[method]}: with 1 model, median {first.rate_decided.median():.0%} and lowest"
                   f" {first.rate_decided.min():.0%}; with {last.models.iloc[0]} models, median"
                   f" {last.rate_decided.median():.0%} and lowest {last.rate_decided.min():.0%}."
                   f" Sets with a false alarm: {int((g.people_flagged > 0).sum())}/{len(g)}.")
    return " ".join(out)


def fig_methods(tp, labels, path):
    """Each method on each model outside the fit (scheme `unseen model`). The traps and the baseline have no fit."""
    methods = ["webdriver", "traps", "captcha", "behavior", "behavior: rhythm", "any layer"]
    tests = model_order(labels) + ["people"]
    cells = [[scheme_cell(tp, m, "seen" if m in ("webdriver", "traps") else "unseen model", t) for m in methods]
             for t in tests]
    values = np.array([[_share(k, d) for k, d in row] for row in cells])
    texts = [[f"{k}/{d}" if d else "no data" for k, d in row] for row in cells]
    fig, ax = plt.subplots(figsize=(7.5, 0.32 * len(tests) + 1.6))
    _heat(ax, values, texts, [_wrap(METHODS[m], 12) for m in methods], _row_names(labels))
    ax.axhline(len(tests) - 1.5, color="white", linewidth=4)
    _colorbar(fig, ax, ax)
    fig.suptitle("Which method finds a model that is not in the fit? (fitted methods: fit on the people and the"
                 " other 7 models)", fontsize=10, x=0.01, ha="left")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def caption_methods(tp, labels):
    models = model_order(labels)

    def share(method, scheme, model):
        return _share(*scheme_cell(tp, method, scheme, model))

    traps = {m: share("traps", "seen", m) for m in models}
    behavior = {m: share("behavior", "unseen model", m) for m in models}
    never = [m for m, r in traps.items() if r == 0]
    best = max(traps, key=traps.get)
    low, high = min(behavior.values()), max(behavior.values())
    found = f"{low:.0%}" if low == high else f"{low:.0%} to {high:.0%}"
    out = (f"Detection rate of each method on each model that was not in the fit (the baseline and the traps have no"
           f" fit). The traps flag no run of {len(never)} of {len(models)} models ({', '.join(never) or 'none'}) and"
           f" at most {traps[best]:.0%} of the runs of one model ({best}). The behavioral detector flags {found} of"
           " the runs of each model.")
    if low >= 0.9 and never:
        out += " Thus the traps depend on the model, and the behavior does not."
    return out


def write(out, sessions, labels, pred):
    """Compute the transfer tables, write them and the figures, and add a section to `report.md`."""
    tp = predict(sessions, labels, pred)
    rates = rate_table(tp)
    count = by_count(sessions, labels)
    # The label and the model of each session are in split.csv. The scheme `one model` has 8 fits for each session,
    # so only its rates are written. Thus the file stays small.
    tp[tp.scheme != "one model"].drop(columns=["label", "model", "browser", "motion"]).round({"score": 3}).to_csv(
        out / "transfer_predictions.csv", index=False)
    rates.to_csv(out / "transfer_rates.csv", index=False)
    count.to_csv(out / "transfer_count.csv", index=False)

    figures = {
        "fig_transfer_schemes.png": (lambda p: fig_schemes(tp, labels, p), caption_schemes(tp, labels)),
        "fig_transfer_matrix.png": (lambda p: fig_matrix(rates, labels, p), caption_matrix(rates, labels)),
        "fig_transfer_scores.png": (lambda p: fig_scores(tp, labels, p), caption_scores(tp)),
        "fig_transfer_count.png": (lambda p: fig_count(count, p), caption_count(count)),
        "fig_transfer_methods.png": (lambda p: fig_methods(tp, labels, p), caption_methods(tp, labels)),
    }
    for name, (draw, _) in figures.items():
        draw(out / name)

    lines = ["", "## Transfer to new models (wad-022)", "",
             "Each fitted detector is fitted again without some models and measured only on them."
             " The people are always in the fit; each person is scored by a fit without this person."
             " A cell is flagged / sessions with data for the method (for the reverse CAPTCHA: the sessions that"
             " reached the check). See \"Transfer to new models\" in `docs/detection.md`.", "",
             "| Scheme | Fit |", "|---|---|", *[f"| `{s}` | {d} |" for s, d in SCHEMES.items()], ""]
    for name, (_, caption) in figures.items():
        lines += [f"![{name}]({name})", "", f"**{name}.** {caption}", ""]
    for method in ["behavior", "captcha", "any layer", "behavior: rhythm", "behavior: mouse"]:
        lines += [f"### {method_name(method)}: each scheme", "", markdown(scheme_table(tp, labels, method)), ""]
    for method in ["behavior", "captcha"]:
        lines += [f"### {METHODS[method]}: fit on one model", "", markdown(matrix_table(rates, labels, method)), ""]
    lines += ["### The number of models in the fit", "", markdown(count_table(count)), ""]
    with open(out / "report.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {name: caption for name, (_, caption) in figures.items()}
