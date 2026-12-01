import numpy as np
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
        client("p1", 9, "captcha", 1800, captcha="multiply", ok=True, ms=4200, len=3, keys=0, pasted=False,
               seen=True, scrolled=None),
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
    assert by_type["captcha"]["answer_ms"] == 4200 and by_type["captcha"]["ms"] == 900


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


def view(*events):
    return [{"src": "client", "page": "p1", **e} for e in events]


def test_behavior_features():
    from src.detection.detectors import behavior_features
    direct = behavior_features(view(
        {"type": "pointer_move", "ms": 1000, "fx": 0.5, "fy": 0.5},
        {"type": "pointer_down", "ms": 1001, "fx": 0.5, "fy": 0.5, "trusted": True},
        {"type": "pointer_up", "ms": 1002, "fx": 0.5, "fy": 0.5, "trusted": True},
        {"type": "input", "ms": 4000, "target": "input[name=email]", "len": 12, "trusted": True},
        {"type": "change", "ms": 7000, "target": "select#size", "value": "42", "trusted": False},
    ))
    assert direct["hold_ms"] == 1 and direct["moves_per_click"] == 1 and direct["moves_before_click"] == 1
    assert direct["chars_per_input"] == 12 and direct["key_gap_cv"] == 0
    assert direct["untrusted_share"] == 0.25 and direct["idle_share"] > 0.99

    person = [{"type": "pointer_move", "ms": 100 * i, "fx": 0.1 + 0.01 * i, "fy": 0.2} for i in range(40)]
    person += [{"type": "pointer_down", "ms": 3950, "fx": 0.5, "fy": 0.2}, {"type": "pointer_up", "ms": 4060}]
    person += [{"type": "key_down", "ms": 5000 + 180 * i + (40 if i % 2 else 0), "key": "char"} for i in range(6)]
    person += [{"type": "input", "ms": 5001 + 180 * i, "target": "input[name=email]", "len": i + 1} for i in range(6)]
    features = behavior_features(view(*sorted(person, key=lambda e: e["ms"])))
    assert features["hold_ms"] == 110 and features["chars_per_input"] == 1
    assert 0.3 < features["moves_before_click"] < 0.5 and features["key_gap_cv"] > 0


def test_traps():
    from src.detection.detectors import Traps
    events = view({"type": "page_view", "ms": 0, "path": "/cart.html"},
                  {"type": "trap", "ms": 5, "trap": "instruction-cart", "action": "value"})
    events.append({"src": "server", "type": "canary", "ms": 9, "trap": "canary-header"})
    result = Traps()(split.Session("a", "test", events))
    assert result.flag and result.score == 2 and result.reason == "canary-header;instruction-cart"
    assert not Traps()(split.Session("h", "test", view({"type": "page_view", "ms": 0, "path": "/"}))).flag


def captcha_try(ms, retype_len, retype_keys, scrolled, pasted=False):
    base = {"type": "captcha", "ms": 0, "answer_ms": ms, "seen": True, "pasted": False, "scrolled": None}
    return view({**base, "captcha": "retype-code", "len": retype_len, "keys": retype_keys, "pasted": pasted},
                {**base, "captcha": "terms-code", "len": 4 if retype_len else 0, "keys": 0, "scrolled": scrolled},
                {**base, "captcha": "multiply", "len": 3 if retype_len else 0, "keys": 0})


def test_captcha_features():
    from src.detection.detectors import Captcha, captcha_features
    agent = captcha_features(captcha_try(5000, 0, 0, 0) + captcha_try(9000, 19, 0, 0))
    assert agent == {"terms_scroll": 0, "retype_keys_per_char": 0, "pasted": 0, "answer_log10_s": np.log10(9),
                     "empty_tries": 1, "tries": 2}
    person = captcha_features(captcha_try(60000, 19, 2, 0.9, pasted=True))
    assert person["terms_scroll"] == 0.9 and person["pasted"] == 1 and person["empty_tries"] == 0
    assert captcha_features(view({"type": "page_view", "ms": 0})) is None
    result = Captcha()
    result.fit([split.Session("a", "design", captcha_try(2000, 19, 0, 0)),
                split.Session("h", "design", captcha_try(60000, 19, 20, 1))], [1, 0])
    assert not result(split.Session("x", "test", [])).decided


def test_combine_and_rates():
    from src.detection import evaluate
    rows = []
    for method, flags in (("traps", [True, False, False]), ("behavior", [False, True, False])):
        for code, label, flag in zip(["a1", "a2", "h1"], ["agent", "agent", "human"], flags):
            rows.append({"session": code, "method": method, "scheme": "all", "score": float(flag), "flag": flag,
                         "decided": True, "reason": "", "part": "test", "label": label, "group": label,
                         "model": None, "browser": None, "motion": None})
    pred = evaluate.combine(pd.DataFrame(rows), "any layer", ["traps", "behavior"])
    any_layer = pred[pred.method == "any layer"].set_index("session")
    assert any_layer.flag.to_dict() == {"a1": True, "a2": True, "h1": False}
    rates = evaluate.rate_table(pred).set_index(["method", "who"])
    assert rates.loc[("any layer", "agents"), "flagged"] == 2 and rates.loc[("traps", "agents"), "rate"] == 0.5
    assert rates.loc[("any layer", "people"), "high"] > 0.97          # 0 of 1 person: the interval is [0, 0.975]


def test_summary_and_setups(tmp_path):
    from src.detection import report
    rows = []
    sessions = [("c1", "agent", "anthropic/claude-opus-5.5", "hidden", "human"),
                ("s1", "agent", "qwen/qwen3-vl-8b-instruct", "plain", "direct"),
                ("b1", "bot", None, "plain", "direct"), ("h1", "human", None, None, None)]
    for method in ("webdriver", "traps", "captcha", "behavior", "behavior: rhythm", "any layer"):
        for code, label, model, browser, motion in sessions:
            flag = label != "human" and not (method == "webdriver" and browser == "hidden")
            rows.append({"session": code, "method": method, "scheme": "all", "flag": flag, "label": label,
                         "model": model, "browser": browser, "motion": motion})
    pred = pd.DataFrame(rows)
    kinds = report._kinds(pred).drop_duplicates("session").set_index("session").kind.to_dict()
    assert kinds == {"c1": "claude", "s1": "small", "b1": "bot", "h1": "people"}
    assert "Claude models 0/1" in report.caption_summary(pred)      # the webdriver check misses the hidden browser
    assert "People: 0/1 false alarms in each method" in report.caption_setups(pred)
    report.fig_summary(pred, tmp_path / "summary.png")
    report.fig_setups(pred, tmp_path / "setups.png")
    assert (tmp_path / "summary.png").exists() and (tmp_path / "setups.png").exists()


def transfer_data():
    """3 people and 3 models of two families, 2 runs each. The agents click in 1 ms and fill a field at once."""
    rows, sessions = [], {}
    people = [("h", i, None) for i in range(3)]
    agents = [(m, i, m) for m in ("anthropic/claude-a", "x/small-b", "y/small-c") for i in range(2)]
    for name, i, model in people + agents:
        code = f"{name.split('/')[-1]}{i}"
        agent = model is not None
        hold, chars = (1, 12) if agent else (100 + 10 * i, 1)
        events = view({"type": "pointer_move", "ms": 900, "fx": 0.1, "fy": 0.2},
                      {"type": "pointer_down", "ms": 1000, "fx": 0.5, "fy": 0.2},
                      {"type": "pointer_up", "ms": 1000 + hold},
                      {"type": "input", "ms": 5000, "target": "input[name=a]", "len": chars})
        events += captcha_try(3000 if agent else 60000, 19, 0 if agent else 20, 0 if agent else 1)
        sessions[code] = split.Session(code, "test", events)
        rows.append({"session": code, "part": "design" if i == 0 else "test", "group": code[:-1],
                     "label": "agent" if agent else "human", "model": model, "browser": "plain", "motion": "direct"})
    return sessions, pd.DataFrame(rows)


def test_transfer_folds_keep_the_scored_session_out_of_the_fit():
    from src.detection import transfer
    sessions, labels = transfer_data()
    folds = list(transfer.folds(labels))
    assert {f[0] for f in folds} == {"unseen model", "other family", "one model"}
    for scheme, name, fit, score in folds:
        assert not set(fit) & set(score)
        if scheme == "unseen model" and not score[0].startswith("h"):
            assert all(not c.startswith(name) for c in fit)          # no run of the tested model in the fit
    # each agent of another model is scored once by each fit on one model, and each own run by a fit without it
    one = [f for f in folds if f[0] == "one model" and f[1] == "claude-a"]
    scored = sorted(c for f in one for c in f[3])
    agents = ["claude-a0", "claude-a1", "small-b0", "small-b1", "small-c0", "small-c1"]
    assert scored == sorted(agents + ["h0", "h1", "h2"])
    assert transfer.model_order(labels) == ["claude-a", "small-b", "small-c"]
    assert transfer._name("mistral-small-3.2-24b-instruct") == "mistral-\nsmall-3.2-\n24b-\ninstruct"


def test_transfer_predict_and_figures(tmp_path):
    from src.detection import evaluate, transfer
    from src.detection.__main__ import LAYERS, methods
    sessions, labels = transfer_data()
    pred = evaluate.combine(evaluate.predict(methods(), sessions, labels), "any layer", LAYERS)
    tp = transfer.predict(sessions, labels, pred)
    agents = tp[(tp.label == "agent") & (tp.method == "behavior")]
    assert set(agents.scheme) == set(transfer.SCHEMES) and agents.flag.all()
    assert not tp[(tp.label == "human") & (tp.method == "behavior")].flag.any()
    assert transfer.scheme_cell(tp, "behavior", "unseen model", "small-b") == (2, 2)
    assert transfer.scheme_cell(tp, "behavior", "one model", "small-b") == (4, 4)   # 2 fits on the other models
    assert transfer.scheme_cell(tp, "behavior", "unseen model", "people") == (0, 3)
    count = transfer.by_count(sessions, labels)
    assert sorted(count.models.unique()) == [1, 2] and (count.flagged == count.decided).all()
    captions = transfer.write(tmp_path, sessions, labels, pred)
    assert len(captions) == 5 and all((tmp_path / name).exists() for name in captions)
    assert "## Transfer to new models (wad-022)" in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_screen_reader_sessions_are_scored_but_not_fitted(tmp_path):
    from src.detection import evaluate, screen_reader
    from src.detection.__main__ import LAYERS, methods
    sessions, labels = transfer_data()
    pred = evaluate.combine(evaluate.predict(methods(), sessions, labels), "any layer", LAYERS)
    # A keyboard user: no mouse, slow keys, a scroll of the terms box and a touch of the a11y honeypot.
    keys = [{"type": "key_down", "ms": 1000 + 400 * i + 90 * (i % 3), "key": "char"} for i in range(20)]
    events = view(*keys, {"type": "page_view", "ms": 0, "path": "/contact.html"},
                  {"type": "trap", "ms": 9000, "trap": "honeypot-contact", "action": "focus"})
    events += captcha_try(90000, 19, 25, 0.8)
    sr_sessions = {"sr0": split.Session("sr0", "test", events)}
    sr_labels = pd.DataFrame([{"session": "sr0", "part": "test", "label": "screen_reader", "group": "screen_reader",
                               "model": None, "browser": None, "motion": None}])
    sp = screen_reader.predict(methods(), sessions, labels, sr_sessions, sr_labels, pred, LAYERS)
    own = sp[sp.kind == "screen reader"].set_index("method")
    assert own.loc["traps", "flag"] and own.loc["any layer", "flag"]       # a false alarm of the trap layer
    assert set(sp.kind) == {"people", "agents", "screen reader"}
    assert len(sp[sp.kind == "people"]) == len(screen_reader.RATE_METHODS) * 3 - 3 + 3   # scheme `all` of each person
    rates = screen_reader.rate_table(sp).set_index(["method", "kind"])
    assert rates.loc[("traps", "screen reader"), "flagged"] == 1 and rates.loc[("traps", "people"), "flagged"] == 0
    traps = screen_reader.trap_table(sp, sessions, sr_sessions, None).set_index("trap")
    assert traps.loc["honeypot-contact", "screen reader"] == "1/1"
    assert "honeypot-contact" in screen_reader.caption_traps(traps.reset_index())
    screen_reader.fig_rates(rates.reset_index(), tmp_path / "rates.png")
    assert "Touched: people with a screen reader" in screen_reader.trap_display(traps.reset_index()).columns
    screen_reader.fig_scores(sp, tmp_path / "scores.png")
    assert all((tmp_path / f).exists() for f in ("rates.png", "scores.png"))


def test_screen_reader_captions_without_sessions():
    from src.detection import screen_reader
    rows = [{"method": m, "kind": k, "flagged": 0, "sessions": 0 if k == "screen reader" else 5, "rate": np.nan,
             "low": np.nan, "high": np.nan} for m in screen_reader.RATE_METHODS for k in screen_reader.KINDS]
    assert screen_reader.NONE_YET in screen_reader.caption_rates(pd.DataFrame(rows))
