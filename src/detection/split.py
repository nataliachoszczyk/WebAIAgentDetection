"""The split of the sessions into a design part and a test part, and the data that the detectors read (wad-013).

The detectors get only `Session.events`: the events without the fields of the setup (see the rule in issue #51).
The labels are in a separate table. Only the fit and the evaluation join them to the sessions.
"""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src.traces import CUT_AFTER_END, read_jsonl, study_sessions

SALT = "wad-013"
# The setup of our laptop: these events are the same in each agent run and differ for each person.
SETUP_EVENTS = {"env", "resize"}
# The study excludes each agent session with a window focus event (EXCLUDED in src/traces.py).
# A detector that uses these events would learn this rule of the study, not the agent.
EXCLUDED_BY_RULE = {"window_focus", "window_blur"}
# Fields that show the setup, the network or the clock of the laptop, or personal data.
DROPPED_FIELDS = {
    "v", "session", "recv", "ptype", "time_origin", "referrer", "ua", "value", "fields", "items", "order", "total",
    "x", "y", "sx", "sy",
}
KEPT_VALUE_EVENTS = {"change"}   # the value of a select field or a check box is an option of the shop, not a text


@dataclass
class Session:
    code: str
    part: str
    events: list = field(repr=False)
    # Only the baseline of wad-014 reads these two values. See "The baseline" in docs/detection.md.
    fingerprint: dict = field(default_factory=dict)


def group_of(s):
    """The group of a session for the split and the tables: people, or the model with the browser and the motion."""
    if s["label"] in ("human", "screen_reader"):
        return s["label"]
    name = s["label"] if s["label"] == "bot" else s["model"].split("/")[-1]
    return f"{name} {s['browser']}/{s['motion']}"


# The labels that no detector uses for a fit.
CONTROLS = ("bot", "screen_reader")


def _rank_key(code):
    return hashlib.sha256(f"{SALT}:{code}".encode()).hexdigest()


def assign_parts(table):
    """Each session is one person or one agent run, so the split by session is a split by person and by run.

    In each group, the sessions in the order of a hash of the code go to `test` and `design` in turn.
    Thus each group has sessions in both parts. The bot and the screen reader sessions are controls and go only to `test`.
    """
    parts = {}
    for _, rows in table.groupby("group"):
        codes = sorted(rows.session, key=_rank_key)
        for i, code in enumerate(codes):
            parts[code] = "test" if rows.label.iloc[0] in CONTROLS or i % 2 == 0 else "design"
    return table.session.map(parts)


def detector_view(events):
    """The events that a detector can read.

    - The setup events and the window focus events are removed.
    - `ts` becomes `ms`, the time from the first event of the session. Thus the clock time of a run is not visible.
      The field `ms` of a `captcha` event becomes `answer_ms`.
    - The pointer position becomes `fx`, `fy`: the share of the window width and height (0 to 1).
    - The scroll position becomes `fsy`: the scroll in window heights.
    - The text of fields and forms is removed. `len` stays.
    """
    events = sorted(events, key=lambda e: (e["ts"], e.get("page", ""), e.get("seq", 0)))
    if not events:
        return []
    t0 = events[0]["ts"]
    sizes, last = {}, (None, None)   # the inner size of the window of each page at the time of the event
    view = []
    for e in events:
        if e["type"] == "env":
            last = sizes[e["page"]] = tuple(int(v) for v in e["env"]["window"].split("x"))
        elif e["type"] == "resize":
            last = sizes[e["page"]] = (e["w"], e["h"])
        if e["type"] in SETUP_EVENTS or e["type"] in EXCLUDED_BY_RULE:
            continue
        out = {k: v for k, v in e.items() if k not in DROPPED_FIELDS or (k == "value" and e["type"] in KEPT_VALUE_EVENTS)}
        if "ms" in out:      # the time of the answer of a `captcha` event; `ms` is now the session time
            out["answer_ms"] = out.pop("ms")
        out["ms"] = out.pop("ts") - t0
        w, h = sizes.get(e.get("page"), last)
        if "x" in e and w:
            out["fx"], out["fy"] = e["x"] / w, e["y"] / h
        if "sy" in e and h:
            out["fsy"] = e["sy"] / h
        view.append(out)
    return view


def fingerprint(events):
    """The two values of the webdriver baseline: `navigator.webdriver` and `HeadlessChrome` in the user agent."""
    envs = [e["env"] for e in events if e["type"] == "env"]
    agents = [env.get("ua", "") for env in envs] + [e.get("ua", "") for e in events if e["type"] == "session_start"]
    return {"webdriver": any(env.get("webdriver") is True for env in envs),
            "headless_ua": any("HeadlessChrome" in (ua or "") for ua in agents)}


# The labels of the main measurement. The screen reader sessions of wad-023 have their own measurement
# (src/detection/screen_reader.py), so that they do not change the split and the rates of wad-031.
MAIN_LABELS = ("human", "agent", "bot")


def load(data_dir="data/shop", labels=MAIN_LABELS):
    """Return the sessions for the detectors (code -> Session) and the label table (one row for each session)."""
    columns = ["session", "part", "label", "group", "model", "browser", "motion"]
    table = pd.DataFrame([s for s in study_sessions(data_dir) if s["label"] in labels])
    if table.empty:
        return {}, pd.DataFrame(columns=columns)
    table["group"] = table.apply(group_of, axis=1)
    table["part"] = assign_parts(table)
    sessions = {}
    for code, part in zip(table.session, table.part):
        events = read_jsonl(Path(data_dir) / "events" / f"{code}.jsonl")
        if code in CUT_AFTER_END:
            end = max(e["ts"] for e in events if e["type"] == "contact")
            events = [e for e in events if e["ts"] <= end]
        sessions[code] = Session(code, part, detector_view(events), fingerprint(events))
    labels = table[columns].reset_index(drop=True)
    return sessions, labels
