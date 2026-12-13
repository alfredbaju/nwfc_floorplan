"""The app keeps its result across widget changes, loads share codes and links, offers alternatives for refused
mixes, and lets the user pick between best-of-N candidates."""

import os
import time
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from sharecode import ShareCode, decode, encode

APP = str(Path(__file__).resolve().parent.parent / "app.py")
SMALL = ShareCode(mode="exact", seed=12345, floors=1, counts={"BED": 1, "BATH": 1, "KIT": 1, "LIV": 1})
SMALL_CODE = encode(SMALL)


def _app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(APP, default_timeout=300)


def _button(at, text):
    return next(b for b in at.button if text in b.label)


def _ok(at):
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]


def _generate_small(at):
    at.checkbox[0].check().run()
    next(r for r in at.radio if r.label == "Seed").set_value("Specific").run()
    next(n for n in at.number_input if n.label == "Seed value").set_value(12345).run()
    _button(at, "Generate").click().run()
    _ok(at)


def test_the_plan_stays_when_the_theme_or_the_scale_changes():
    at = _app().run()
    _generate_small(at)
    assert [c.value for c in at.code] == [SMALL_CODE]
    first_result = at.session_state["result"]

    next(s for s in at.selectbox if s.label == "Theme").select("Ivory Sage").run()
    _ok(at)
    assert [c.value for c in at.code] == [SMALL_CODE]
    assert at.session_state["result"] is first_result   # redrawn, not regenerated

    next(c for c in at.checkbox if c.label.startswith("Show room areas")).check().run()
    next(n for n in at.number_input if n.label == "Metres per tile").set_value(0.5).run()
    _ok(at)
    assert [c.value for c in at.code] == [SMALL_CODE]
    assert any("m\u00b2" in p.proto.text for p in at.get("progress"))   # the area breakdown now shows metres squared


def test_downloads_are_offered_for_pdf_svg_and_json():
    at = _app().run()
    _generate_small(at)
    labels = [d.proto.label for d in at.get("download_button")]
    assert any("PDF" in t for t in labels) and any("SVG" in t for t in labels) and any("JSON" in t for t in labels)


def test_loading_a_share_code_fills_the_widgets_and_generates_that_layout():
    at = _app().run()
    at.text_input[0].set_value(SMALL_CODE).run()
    _button(at, "Load code").click().run()
    _ok(at)
    assert at.session_state["zoning"] is True and at.session_state["n_bed"] == 1
    assert at.session_state["seed_mode"] == "Specific" and at.session_state["seed_value"] == 12345
    assert [c.value for c in at.code] == [SMALL_CODE]


def test_a_mistyped_share_code_shows_a_message_and_generates_nothing():
    at = _app().run()
    at.text_input[0].set_value(SMALL_CODE[:-1] + ("A" if SMALL_CODE[-1] != "A" else "B")).run()
    _button(at, "Load code").click().run()
    assert not at.exception
    assert any("check letter" in e.value for e in at.error)
    assert not at.code


def test_a_link_with_a_code_generates_on_the_first_visit():
    at = _app()
    at.query_params["code"] = SMALL_CODE
    at.run()
    _ok(at)
    assert [c.value for c in at.code] == [SMALL_CODE]


def test_choosing_several_living_rooms_does_not_freeze_the_page():
    """A one-floor house may have 1 to 4 living rooms. Setting them used to run a grid search inside the page's own thread (9 s to
    minutes, the server unresponsive); the page now only reads the grid the generator uses, from the cache."""
    at = _app().run()
    at.checkbox[0].check().run()
    t0 = time.monotonic()
    next(n for n in at.number_input if n.label == "Living rooms").set_value(3).run()
    assert time.monotonic() - t0 < 5
    _ok(at)
    assert any("Auto-sized grid" in c.value for c in at.caption)
    assert not _button(at, "Generate").disabled
    next(n for n in at.number_input if n.label == "Living rooms").set_value(4).run()
    _ok(at)


def test_a_refused_mix_offers_a_one_click_alternative():
    at = _app().run()
    at.checkbox[0].check().run()
    at.slider[0].set_value(2).run()
    next(n for n in at.number_input if n.label.startswith("Kitchens")).set_value(2).run()
    assert at.error                                   # refused
    assert _button(at, "Generate").disabled
    # 2 floors, 1 bedroom, 1 bathroom is itself refused with one kitchen (13 Dec), so the nearest mix is 2 bedrooms
    hint = next(b for b in at.button if b.label.startswith("Try"))
    hint.click().run()
    assert not at.error and not at.exception
    assert not _button(at, "Generate").disabled


@pytest.mark.slow
def test_choosing_another_candidate_switches_the_plan_and_its_code():
    at = _app().run()
    at.checkbox[0].check().run()
    next(s for s in at.slider if s.label.startswith("Candidates")).set_value(2).run()
    next(r for r in at.radio if r.label == "Seed").set_value("Specific").run()
    next(n for n in at.number_input if n.label == "Seed value").set_value(12345).run()
    _button(at, "Generate").click().run()
    _ok(at)
    assert len(at.session_state["result"]["cands"]) == 2
    before = at.code[0].value
    _button(at, "Show this one").click().run()
    _ok(at)
    assert at.session_state["result"]["chosen"] == 1
    after = at.code[0].value
    assert after != before and decode(after).seed == at.session_state["result"]["cands"][1]["seed"]


def test_two_random_generations_of_the_same_request_give_different_layouts():
    at = _app().run()
    at.checkbox[0].check().run()
    codes = []
    for _ in range(2):
        _button(at, "Generate").click().run()
        _ok(at)
        codes.append(at.code[0].value)
    assert codes[0] != codes[1]
    assert decode(codes[0]).seed != decode(codes[1]).seed


def test_a_generation_that_cannot_finish_in_time_stops_at_the_limit_and_says_so(monkeypatch):
    """With a 4 s limit a heavy 3-floor request cannot finish: the app must stop and report it, not run on."""
    monkeypatch.setenv("NWFC_TIME_LIMIT_SECONDS", "4")
    at = _app().run()
    at.checkbox[0].check().run()
    at.slider[0].set_value(3).run()
    for label, value in (("Bedrooms (total)", 8), ("Bathrooms (total)", 8), ("Balconies (upper floors only, total)", 3)):
        next(n for n in at.number_input if n.label == label).set_value(value)
    at.run()
    t0 = time.monotonic()
    _button(at, "Generate").click().run()
    took = time.monotonic() - t0
    assert not at.exception
    assert any("4 s limit" in e.value for e in at.error), [e.value for e in at.error]
    assert took < 15.0, took
    assert not at.code                                   # nothing is shown rather than an unfinished plan
