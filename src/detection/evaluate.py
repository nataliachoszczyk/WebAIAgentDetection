"""The measurement of the detectors: the decisions for each session, and the rates with their intervals (wad-019)."""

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
    return {"human": "people", "agent": "agents", "bot": "bot"}[label]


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
        rows = [{"session": c, **(det.features_of(sessions[c]) or {})} for c in labels.session]
        features[det.name] = pd.DataFrame(rows).merge(labels[["session", "part", "label", "group"]], on="session")
        det.fit([sessions[c] for c in design.session], _target(design))
        weights += [{"method": det.name, "feature": k, "weight": w} for k, w in det.coefficients().items()]
    return features, pd.DataFrame(weights)
