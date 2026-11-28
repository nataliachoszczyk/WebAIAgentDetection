import json

from src.traces import EXCLUDED, check, outside_inputs, study_sessions


def write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records))


def client(page, seq, kind, **fields):
    return {"v": 1, "session": "s", "src": "client", "recv": 1000 + seq, "page": page, "seq": seq, "t": seq,
            "ts": 1000 + seq, "type": kind, "path": "/", **fields}


def test_selection_and_check(tmp_path):
    excluded = next(iter(EXCLUDED))
    write(tmp_path / "sessions.jsonl", [
        {"session": "h1", "label": "human", "note": "group1", "created": 1}, {"session": "h1", "started": 2},
        {"session": excluded, "label": "human", "note": "group1", "created": 1}, {"session": excluded, "started": 2},
        {"session": "t1", "label": "human", "note": "start-test", "created": 1}, {"session": "t1", "started": 2},
        {"session": "a1", "label": "agent", "model": "m", "note": "browser=plain motion=direct effort=medium agent=2 run=wad-009",
         "created": 1}, {"session": "a1", "started": 2},
        {"session": "a0", "label": "agent", "model": "m", "note": "browser=plain run=wad-009", "created": 1},
        {"session": "a0", "started": 2},
        {"session": "n1", "label": "human", "note": "group1", "created": 1},
    ])
    items = [{"product": "ridge-runner", "color": "Moss", "size": 43}, {"product": "alder-trek", "color": "Tan", "size": 42}]
    write(tmp_path / "events" / "h1.jsonl", [
        client("p1", 0, "page_view", title="", referrer="", time_origin=0), client("p1", 1, "page_hide"),
        client("p2", 0, "page_view", title="", referrer="", time_origin=0), client("p2", 2, "page_hide", extra=1),
        {"v": 1, "session": "h1", "src": "server", "recv": 5, "ts": 5, "type": "order", "order": "PS-1",
         "items": items, "total": 1, "fields": {}},
    ])
    write(tmp_path / "agent" / "a1.jsonl", [{"type": "summary", "end": "finish", "steps": 3, "cost": 0.01}])

    assert [s["session"] for s in study_sessions(tmp_path)] == ["h1", "a1"]
    rows = {r["session"]: r for r in check(tmp_path, tmp_path / "agent")}
    assert rows[excluded]["reason"] == EXCLUDED[excluded]
    assert rows["a0"]["reason"] == "older version of the agent"
    assert rows["t1"]["reason"] == "test of the setup" and rows["n1"]["reason"] == "never started"
    assert rows["a1"]["browser"] == "plain" and rows["a1"]["run"] == "wad-009" and rows["a1"]["agent_end"] == "finish"
    h1 = rows["h1"]
    assert h1["pages"] == 2 and h1["seq_gaps"] == 1 and h1["pages_no_hide"] == 0
    assert h1["unknown_fields"] == "page_hide.extra=1"
    assert h1["task1_ok"] and h1["task2_ok"] and h1["ordered"] and not h1["contact"]
    assert h1["problems"] == "seq_gaps=1;unknown fields"
    assert rows["a1"]["problems"] == "no events"


def test_focus_and_outside_inputs(tmp_path):
    steps = [{"type": "step", "ts": 1000, "calls": [{"name": "click", "ts": 1500}, {"name": "type_text", "ts": 3000}]},
             {"type": "step", "ts": 9000, "calls": [{"name": "click", "ts": 9400}]}]
    events = [client("p1", 0, "click", target="a"), client("p1", 1, "key_down", key="char")]
    events[0]["ts"], events[1]["ts"] = 1400, 2500      # in the calls of step 1
    late_key = client("p1", 2, "key_down", key="char")
    late_key["ts"] = 6000                               # the model thinks: no call runs
    assert outside_inputs(events, steps) == 0
    assert outside_inputs(events + [late_key], steps) == 1

    write(tmp_path / "sessions.jsonl", [
        {"session": "a2", "label": "agent", "model": "m", "note": "browser=hidden motion=human effort=medium agent=2 run=wad-010",
         "created": 1}, {"session": "a2", "started": 2}])
    blur = client("p1", 3, "window_blur")
    write(tmp_path / "events" / "a2.jsonl", [client("p1", 0, "page_view", title="", referrer="", time_origin=0)]
          + [dict(e, seq=i + 1) for i, e in enumerate(events + [late_key])] + [blur, client("p1", 4, "page_hide")])
    write(tmp_path / "agent" / "a2.jsonl", steps + [{"type": "summary", "end": "finish", "steps": 2, "cost": 0.01}])
    row = check(tmp_path, tmp_path / "agent")[0]
    assert row["focus_events"] == 1 and row["outside_inputs"] == 1
    assert row["problems"] == "focus events=1;input outside the agent=1"
