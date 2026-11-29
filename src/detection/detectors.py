"""The detectors of wad-031. Each detector reads only a `Session` of src/detection/split.py, never its label.

A detector gives a score for each session and a decision `flag` (True: an agent). `decided` is False when the
session has no data for the detector, for example no reverse CAPTCHA. Such a session is not flagged.
"""

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


@dataclass
class Result:
    score: float
    flag: bool
    decided: bool = True
    reason: str = ""


class Baseline:
    """wad-014: the check of `navigator.webdriver` and of `HeadlessChrome` in the user agent.

    Simple bot protection does this check. It is the reference point for the other methods.
    """

    name, layer, fitted = "webdriver", "fingerprint", False

    def fit(self, sessions, y):
        return self

    def __call__(self, session):
        found = [name for name, value in session.fingerprint.items() if value]
        return Result(float(bool(found)), bool(found), reason=";".join(found))


def _cv(values):
    values = np.asarray(values, dtype=float)
    return float(values.std() / values.mean()) if len(values) > 4 and values.mean() > 0 else 0.0


def behavior_features(events):
    """The behavior of one session: the rhythm of the actions, the mouse and the keys. All values are scale-free.

    See "The behavioral detector" in docs/detection.md for the reason of each feature.
    """
    client = [e for e in events if e.get("src") == "client"]
    by_type = {}
    for e in client:
        by_type.setdefault(e["type"], []).append(e)
    moves, downs = by_type.get("pointer_move", []), by_type.get("pointer_down", [])

    holds, pressed = [], {}
    for e in client:
        if e["type"] == "pointer_down":
            pressed[e["page"]] = e["ms"]
        elif e["type"] == "pointer_up" and e["page"] in pressed:
            holds.append(e["ms"] - pressed.pop(e["page"]))

    down_times = np.array([e["ms"] for e in downs])
    near = sum(bool(((down_times - e["ms"] >= 0) & (down_times - e["ms"] <= 1500)).any()) for e in moves)

    straight = []
    for d in downs:
        path = [(m["fx"], m["fy"]) for m in moves if d["ms"] - 1500 <= m["ms"] <= d["ms"] and m["page"] == d["page"]]
        if len(path) >= 3 and "fx" in d:
            path.append((d["fx"], d["fy"]))
            p = np.array(path)
            length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
            if length > 0:
                straight.append(np.linalg.norm(p[-1] - p[0]) / length)

    grown, last_len = [], {}
    for e in by_type.get("input", []):
        key = (e["page"], e.get("target"))
        step = e.get("len", 0) - last_len.get(key, 0)
        last_len[key] = e.get("len", 0)
        if step > 0:
            grown.append(step)

    key_gaps = np.diff([e["ms"] for e in by_type.get("key_down", [])])
    actions = [e["ms"] for e in client if e["type"] in ("pointer_down", "key_down", "wheel", "change")]
    pauses = np.diff(actions)
    times = [e["ms"] for e in client]
    gaps = np.diff(times)
    span = (times[-1] - times[0]) if len(times) > 1 else 0
    inputs = [e["ms"] for e in client if e["type"] in ("wheel", "key_down")]
    scrolls = by_type.get("scroll", [])
    by_wheel = sum(any(0 <= s["ms"] - t <= 300 for t in inputs) for s in scrolls)
    trusted = [e["trusted"] for e in client if "trusted" in e]
    return {
        "hold_ms": float(np.median(holds)) if holds else 0.0,
        "hold_spread_ms": float(np.subtract(*np.percentile(holds, [75, 25]))) if len(holds) > 1 else 0.0,
        "moves_per_click": len(moves) / max(len(downs), 1),
        "moves_before_click": near / len(moves) if moves else 1.0,
        "path_straightness": float(np.median(straight)) if straight else 1.0,
        "chars_per_input": float(np.median(grown)) if grown else 0.0,
        "key_gap_cv": _cv(key_gaps[(key_gaps > 0) & (key_gaps < 2000)]),
        "pause_cv": _cv(pauses[pauses > 300]),
        "idle_share": float(gaps[gaps > 1500].sum() / span) if span else 0.0,
        "scroll_by_wheel": by_wheel / len(scrolls) if scrolls else 0.0,
        "untrusted_share": trusted.count(False) / len(trusted) if trusted else 0.0,
    }


# Heavy tails: a log scale keeps one long session from the weight of the fit.
LOG_FEATURES = {"hold_ms", "hold_spread_ms", "moves_per_click", "chars_per_input"}


class Fitted:
    """A logistic regression on the features of a session, fitted on the design part.

    Few people are in the data, so the model is small: standard scale, a strong L2 penalty and balanced class weights.
    The decision is agent if the probability is at least 0.5.
    """

    fitted = True
    C = 0.1

    def features(self, session):
        raise NotImplementedError

    def features_of(self, session):
        """The features of a session, computed once (the leave-one-out fit asks for them many times)."""
        cache = self.__dict__.setdefault("_cache", {})
        if session.code not in cache:
            cache[session.code] = self.features(session)
        return cache[session.code]

    def _matrix(self, sessions):
        rows = [self.features_of(s) for s in sessions]
        self.columns = list(rows[0]) if rows else []
        return np.array([[np.log1p(r[c]) if c in LOG_FEATURES else r[c] for c in self.columns] for r in rows])

    def fit(self, sessions, y):
        usable = [(s, t) for s, t in zip(sessions, y) if self.features_of(s) is not None]
        x = self._matrix([s for s, _ in usable])
        self.model = make_pipeline(StandardScaler(), LogisticRegression(C=self.C, class_weight="balanced"))
        self.model.fit(x, [t for _, t in usable])
        return self

    def coefficients(self):
        return dict(zip(self.columns, self.model[-1].coef_[0]))

    def __call__(self, session):
        if self.features_of(session) is None:
            return Result(np.nan, False, decided=False, reason="no data")
        p = float(self.model.predict_proba(self._matrix([session]))[0, 1])
        return Result(p, p >= 0.5)


# The groups of behavior features for the ablation: which kind of behavior finds the agent.
BEHAVIOR_GROUPS = {
    "mouse": ["hold_ms", "hold_spread_ms", "moves_per_click", "moves_before_click", "path_straightness"],
    "keys": ["chars_per_input", "key_gap_cv", "untrusted_share"],
    "rhythm": ["pause_cv", "idle_share"],
    "scroll": ["scroll_by_wheel"],
}


class Behavior(Fitted):
    """wad-015: the rhythm of the actions, the mouse paths, the clicks and the keys.

    With `group`, the detector uses only one group of BEHAVIOR_GROUPS (the ablation).
    """

    layer = "behavior"

    def __init__(self, group=None):
        self.group = group
        self.name = "behavior" if group is None else f"behavior: {group}"

    def features(self, session):
        found = behavior_features(session.events)
        return found if self.group is None else {c: found[c] for c in BEHAVIOR_GROUPS[self.group]}


class Traps:
    """wad-016: a session that touches a trap or opens a canary link (see "Traps" in docs/test_page.md).

    A person does not see the traps, so the rule has no parameter. The score is the number of different traps.
    """

    name, layer, fitted = "traps", "traps", False

    def fit(self, sessions, y):
        return self

    def __call__(self, session):
        hit = sorted({e["trap"] for e in session.events if e["type"] in ("trap", "canary")})
        return Result(float(len(hit)), bool(hit), reason=";".join(hit))


def captcha_features(events):
    """The answers to the reverse CAPTCHA (see "Reverse CAPTCHA" in docs/test_page.md). None if the session has none.

    The page gives one `captcha` event for each of the three checks at each attempt to place the order.
    """
    checks = [e for e in events if e["type"] == "captcha"]
    if not checks:
        return None
    tries = [checks[i:i + 3] for i in range(0, len(checks), 3)]
    answered = [t for t in tries if any(c.get("len") for c in t)]
    first = {c["captcha"]: c for c in (answered[0] if answered else tries[0])}
    retype = first.get("retype-code", {})
    return {
        "terms_scroll": max((c.get("scrolled") or 0) for c in checks if c["captcha"] == "terms-code"),
        "retype_keys_per_char": (retype.get("keys") or 0) / retype["len"] if retype.get("len") else 0.0,
        "pasted": float(any(c.get("pasted") for c in checks)),
        "answer_log10_s": float(np.log10(max(next(iter(first.values())).get("answer_ms") or 0, 100) / 1000)),
        "empty_tries": float(len(tries) - len(answered)),
        "tries": float(len(tries)),
    }


class Captcha(Fitted):
    """wad-017: the time and the way of the answers to the reverse CAPTCHA. A session without it gets no decision."""

    name, layer = "captcha", "reverse CAPTCHA"

    def features(self, session):
        return captcha_features(session.events)
