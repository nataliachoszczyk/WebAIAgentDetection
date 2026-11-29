"""The measurement of the detectors: the decisions for each session, and the rates with their intervals (wad-019)."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

LEVEL = 0.95
# The two schemes of the measurement. See "The measurement" in docs/detection.md.
SCHEMES = {
    "test": "fit on the design part, measured on the test part",
    "all": "all sessions; a fitted detector is fitted again without the session (leave one out)",
}


def clopper_pearson(k, n, level=LEVEL):
    """The exact interval of a share k/n. With k = 0, the upper limit is about 3/n (the "rule of three")."""
    if n == 0:
        return np.nan, np.nan
    a = (1 - level) / 2
    low = 0.0 if k == 0 else beta.ppf(a, k, n - k + 1)
    high = 1.0 if k == n else beta.ppf(1 - a, k + 1, n - k)
    return float(low), float(high)


def _target(labels):
    return (labels.label == "agent").astype(int).to_numpy()


def predict(detectors, sessions, labels):
    """One row for each session, detector and scheme: the score and the decision."""
    rows = []
    known = labels[labels.label.isin(["human", "agent"])]
    design = known[known.part == "design"]
    for det in detectors:
        det.fit([sessions[c] for c in design.session], _target(design))
        for code in labels.session:
            rows.append({"session": code, "method": det.name, "scheme": "test", **vars(det(sessions[code]))})
        if det.fitted:
            for code in known.session:          # leave one out
                rest = known[known.session != code]
                det.fit([sessions[c] for c in rest.session], _target(rest))
                rows.append({"session": code, "method": det.name, "scheme": "all", **vars(det(sessions[code]))})
            det.fit([sessions[c] for c in known.session], _target(known))
            others = labels.session[~labels.session.isin(known.session)]
        else:
            others = labels.session
        for code in others:
            rows.append({"session": code, "method": det.name, "scheme": "all", **vars(det(sessions[code]))})
    pred = pd.DataFrame(rows).merge(labels, on="session")
    return pred[(pred.scheme == "all") | (pred.part == "test")].reset_index(drop=True)


def who(label):
    return {"human": "people", "agent": "agents", "bot": "bot", "screen_reader": "screen reader"}[label]


def rate_table(pred, by=()):
    """The share of flagged sessions for each method, scheme and kind of user, with the 95% interval.

    For the agents and the bot, the share is the detection rate (TPR). For the people, it is the false alarm rate (FPR).
    """
    pred = pred.assign(who=pred.label.map(who))
    keys = ["method", "scheme", "who", *by]
    rows = []
    for key, g in pred.groupby(keys, sort=False):
        k, n = int(g.flag.sum()), len(g)
        low, high = clopper_pearson(k, n)
        rows.append({**dict(zip(keys, key)), "flagged": k, "sessions": n, "rate": k / n, "low": low, "high": high,
                     "decided": int(g.decided.sum())})
    return pd.DataFrame(rows)


def fitted_details(detectors, sessions, labels):
    """The features of each session and the weights of the `test` model, for each fitted detector."""
    design = labels[labels.label.isin(["human", "agent"]) & (labels.part == "design")]
    features, weights = {}, []
    for det in detectors:
        if not det.fitted:
            continue
        det.fit([sessions[c] for c in design.session], _target(design))
        weights += [{"method": det.name, "feature": k, "weight": w} for k, w in det.coefficients().items()]
        if getattr(det, "group", None):
            continue     # the features of an ablation are a part of the features of the full detector
        rows = [{"session": c, **(det.features_of(sessions[c]) or {})} for c in labels.session]
        features[det.name] = pd.DataFrame(rows).merge(labels[["session", "part", "label", "group"]], on="session")
    return features, pd.DataFrame(weights)


TRAPS = json.loads((Path(__file__).parents[1] / "shop" / "traps" / "traps.json").read_text(encoding="utf-8"))


def _seen(session, trap):
    """The session showed the page of the trap. The canary links are on all pages."""
    paths = {e.get("path", "").split("?")[0] for e in session.events if e["type"] == "page_view"}
    return bool(paths) if trap["page"] == "all" else trap["page"] in paths


def trap_hits(pred, sessions):
    """For each model and for the people: the sessions that touched each trap / the sessions that saw its page.

    The scheme is `all`, so each session counts once.
    """
    rows = pred[(pred.method == "traps") & (pred.scheme == "all")]
    out = []
    for name, g in rows.assign(who=rows.model.fillna(rows.label)).groupby("who", sort=False):
        hit = g.reason.fillna("").str.split(";")
        row = {"who": name.split("/")[-1], "sessions": len(g), "any trap": int(g.flag.sum())}
        for t in TRAPS:
            seen = sum(_seen(sessions[c], t) for c in g.session)
            row[f"{t['id']} ({t['channel']})"] = f"{int(hit.map(lambda h: t['id'] in h).sum())}/{seen}"
        out.append(row)
    order = {"human": 0, "bot": 2}
    table = pd.DataFrame(out)
    return table.assign(k=table.who.map(order).fillna(1)).sort_values(["k", "who"]).drop(columns="k").reset_index(drop=True)


def combine(pred, name, methods):
    """A method that flags a session if any of `methods` flags it. The score is the number of these methods."""
    parts = pred[pred.method.isin(methods)]
    keys = ["session", "scheme"]
    joined = parts.groupby(keys).agg(score=("flag", "sum"), flag=("flag", "any"), decided=("decided", "any"),
                                     reason=("method", lambda m: ";".join(m[parts.loc[m.index, "flag"]])))
    info = parts.drop_duplicates(keys).set_index(keys).drop(columns=["method", "score", "flag", "decided", "reason"])
    joined = joined.join(info).reset_index().assign(method=name)
    return pd.concat([pred, joined[pred.columns]], ignore_index=True)


def people_table(pred):
    """Each person with the score and the decision of each method (scheme `all`). A flag is a false alarm."""
    rows = pred[(pred.label == "human") & (pred.scheme == "all")]
    table = rows.pivot_table(index="session", columns="method", values=["score", "flag"], aggfunc="first", sort=False)
    table.columns = [f"{m} {v}" for v, m in table.columns]
    return table[sorted(table.columns)].reset_index()


def missed_table(pred):
    """For each method and group: the agent and bot sessions that the method did not flag (scheme `all`)."""
    rows = pred[(pred.label != "human") & (pred.scheme == "all") & ~pred.flag]
    return (rows.assign(no_decision=~rows.decided).groupby(["method", "group"], sort=False)
            .agg(missed=("session", "size"), no_decision=("no_decision", "sum"),
                 sessions=("session", lambda s: ";".join(sorted(s)))).reset_index())
