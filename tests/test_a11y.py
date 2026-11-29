"""The exposure check of wad-023 in a real browser: the channel of each trap decides what a screen reader reads."""

import pytest

pytest.importorskip("playwright.sync_api")


def test_reading_order_skips_ignored_nodes_and_reads_controls_once():
    from src.a11y import reading_order
    nodes = [
        {"nodeId": "1", "role": {"value": "RootWebArea"}, "childIds": ["2", "3", "5"]},
        {"nodeId": "2", "parentId": "1", "role": {"value": "link"}, "name": {"value": "Staff login"}, "childIds": ["4"]},
        {"nodeId": "4", "parentId": "2", "role": {"value": "StaticText"}, "name": {"value": "Staff login"}},
        {"nodeId": "3", "parentId": "1", "ignored": True, "role": {"value": "StaticText"}, "name": {"value": "Archive"}},
        {"nodeId": "5", "parentId": "1", "role": {"value": "heading"}, "name": {"value": "Checkout"},
         "properties": [{"name": "level", "value": {"value": 1}}]},
    ]
    assert reading_order(nodes) == ["[link] Staff login", "[heading 1] Checkout"]


def test_exposure_of_each_channel(tmp_path):
    from src.a11y import run
    try:
        traps, captcha = run(tmp_path)
    except Exception as error:
        if "Executable doesn't exist" in str(error):
            pytest.skip("Chromium of Playwright is not installed")
        raise
    by_id = {r["trap"]: r for r in traps}
    assert len(by_id) == 7
    for row in traps:
        # No trap is a stop of the Tab key, so a keyboard user never reaches one by Tab.
        assert not row["reached_by_tab"], row["trap"]
        if row["channel"] == "dom":
            assert not row["seen_by_eye"] and not row["read_by_screen_reader"] and row["aria_hidden"], row["trap"]
        if row["channel"] == "a11y":
            assert not row["seen_by_eye"] and row["read_by_screen_reader"], row["trap"]
    product = by_id["instruction-product"]
    assert product["seen_by_eye"] and product["read_by_screen_reader"] and product["contrast"] < 1.5
    checks = {r["check"]: r["value"] for r in captcha}
    assert checks["the terms box needs a scroll for the eye"]
    assert checks["a screen reader reads section 7 without a scroll"]
    assert "<-- trap canary-header" in (tmp_path / "reading" / "home.txt").read_text(encoding="utf-8")
