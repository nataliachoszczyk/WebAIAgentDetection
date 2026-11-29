import pandas as pd

from src.detection import split


def client(page, seq, kind, ts, **fields):
    return {"v": 1, "session": "s", "src": "client", "recv": ts + 50, "page": page, "seq": seq, "t": seq,
            "ts": ts, "type": kind, "path": "/", **fields}


ENV = {"ua": "Mozilla/5.0 HeadlessChrome/140", "webdriver": True, "window": "1000x500", "platform": "Linux"}


def test_detector_view_removes_the_setup():
    events = [
        {"v": 1, "session": "s", "src": "server", "recv": 900, "ts": 900, "type": "session_start", "ua": "x", "again": False},
        client("p1", 0, "page_view", 1000, title="Shop", referrer="https://a/join/secret", time_origin=990),
        client("p1", 1, "env", 1001, env=ENV),
        client("p1", 2, "pointer_move", 1100, x=500, y=250, ptype="mouse"),
        client("p1", 3, "resize", 1200, w=2000, h=1000),
        client("p1", 4, "click", 1300, x=500, y=250, button=0, target="a", text="Go", href=None, trusted=True),
        client("p1", 5, "input", 1400, target="input[name=email]", value="ann@example.com", len=15, itype="insertText"),
        client("p1", 6, "scroll", 1500, sx=0, sy=2000),
        client("p1", 7, "window_blur", 1600),
        client("p1", 8, "change", 1700, target="select#sort", value="price-asc", trusted=True),
    ]
    view = split.detector_view(events)
    types = [e["type"] for e in view]
    assert "env" not in types and "resize" not in types and "window_blur" not in types
    forbidden = {"ua", "x", "y", "sx", "sy", "recv", "ts", "referrer", "time_origin", "ptype", "session"}
    assert all(not (forbidden & set(e)) for e in view)
    by_type = {e["type"]: e for e in view}
    assert by_type["session_start"]["ms"] == 0 and by_type["page_view"]["ms"] == 100
    assert by_type["pointer_move"]["fx"] == 0.5 and by_type["pointer_move"]["fy"] == 0.5
    assert by_type["click"]["fx"] == 0.25          # after the resize to 2000x1000
    assert by_type["scroll"]["fsy"] == 2.0
    assert "value" not in by_type["input"] and by_type["input"]["len"] == 15
    assert by_type["change"]["value"] == "price-asc"


def test_fingerprint():
    events = [client("p1", 0, "env", 1, env=ENV)]
    assert split.fingerprint(events) == {"webdriver": True, "headless_ua": True}
    person = [client("p1", 0, "env", 1, env={"ua": "Mozilla/5.0 Chrome/140", "webdriver": False, "window": "1x1"})]
    assert split.fingerprint(person) == {"webdriver": False, "headless_ua": False}


def test_parts_are_balanced_in_each_group():
    rows = [{"session": f"h{i}", "label": "human", "group": "human"} for i in range(7)]
    rows += [{"session": f"a{i}", "label": "agent", "group": "m plain/direct"} for i in range(5)]
    rows += [{"session": f"b{i}", "label": "bot", "group": "bot plain/direct"} for i in range(3)]
    table = pd.DataFrame(rows)
    table["part"] = split.assign_parts(table)
    counts = table.groupby(["group", "part"]).size().to_dict()
    assert counts == {("human", "test"): 4, ("human", "design"): 3, ("m plain/direct", "test"): 3,
                      ("m plain/direct", "design"): 2, ("bot plain/direct", "test"): 3}
    # The part of a session depends only on its code and its group, not on the order of the rows.
    again = table.sample(frac=1, random_state=1).reset_index(drop=True)
    assert dict(zip(again.session, split.assign_parts(again))) == dict(zip(table.session, table.part))


def test_clopper_pearson():
    from src.detection.evaluate import clopper_pearson
    low, high = clopper_pearson(0, 8)
    assert low == 0 and abs(high - 0.369) < 0.001          # about 3/8, the "rule of three"
    low, high = clopper_pearson(5, 5)
    assert high == 1 and abs(low - 0.478) < 0.001


def test_baseline():
    from src.detection.detectors import Baseline
    plain = split.Session("a", "test", [], {"webdriver": True, "headless_ua": True})
    hidden = split.Session("b", "test", [], {"webdriver": False, "headless_ua": False})
    assert Baseline()(plain).flag and Baseline()(plain).reason == "webdriver;headless_ua"
    assert not Baseline()(hidden).flag
