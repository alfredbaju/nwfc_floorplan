"""Colour themes: the set, the default, readability, CSS, themed figures and the app's theme picker."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import matplotlib
matplotlib.use("Agg")

from themes import (DEFAULT_THEME, ROOM_TYPES, THEMES, contrast, contrast_report, get_theme, readable_on,
                    swatch_html, theme_css, theme_names)

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_five_themes_three_dark_two_light_and_dark_is_the_default():
    assert len(THEMES) == 5
    assert len(theme_names("dark")) == 3 and len(theme_names("light")) == 2
    assert get_theme(DEFAULT_THEME).mode == "dark"
    assert get_theme("no such theme").name == DEFAULT_THEME


def test_every_colour_is_a_valid_hex():
    for t in THEMES.values():
        for field in ("bg", "panel", "panel_alt", "border", "text", "muted", "accent", "accent_text", "accent2",
                      "good", "warn", "bad", "plot_bg", "wall", "door", "soft_line"):
            v = getattr(t, field)
            assert len(v) == 7 and v[0] == "#" and int(v[1:], 16) >= 0, (t.name, field, v)
        assert set(t.rooms) == set(ROOM_TYPES), t.name


@pytest.mark.parametrize("name", list(THEMES))
def test_text_pairs_are_readable(name):
    report = contrast_report(THEMES[name])
    for pair, ratio in report.items():
        floor = 3.0 if pair in ("door on plot", "accent2 on panel", "accent on bg") else 4.5   # WCAG AA
        assert ratio >= floor, (name, pair, ratio)


@pytest.mark.parametrize("name", list(THEMES))
def test_room_labels_are_readable_on_their_fill(name):
    palette = THEMES[name].figure_palette()
    for rt, fill in palette["rooms"].items():
        if rt != "EXT":
            assert contrast(fill, palette["label_on"][rt]) >= 4.5, (name, rt, fill)


def test_light_themes_are_lighter_than_dark_ones():
    from themes import _lum
    assert all(_lum(t.bg) > 0.5 for t in THEMES.values() if t.mode == "light")
    assert all(_lum(t.bg) < 0.1 for t in THEMES.values() if t.mode == "dark")


def test_readable_on_picks_the_better_of_two():
    assert readable_on("#000000") == "#ffffff"
    assert readable_on("#ffffff") != "#ffffff"


def test_css_uses_the_theme_colours_and_the_right_colour_scheme():
    for t in THEMES.values():
        css = theme_css(t)
        assert t.bg in css and t.accent in css and t.text in css
        assert f"color-scheme: {t.mode}" in css
        assert css.lstrip().startswith("<style>") and css.rstrip().endswith("</style>")
    assert swatch_html(THEMES[DEFAULT_THEME]).count("<span") == 9


@pytest.fixture(scope="module")
def tileset_and_grid():
    from tileset import Tileset
    ts = Tileset.load("data/tileset_core.json")
    ids = [tid for tid, tile in ts.tiles.items()]
    return ts, [[ids[0], ids[0]], [ids[0], ids[0]]]


@pytest.mark.parametrize("name", list(THEMES))
def test_figure_follows_the_theme(name, tileset_and_grid):
    import matplotlib.pyplot as plt
    from visualize import render_floor_plan
    ts, grid = tileset_and_grid
    t = THEMES[name]
    fig = render_floor_plan(grid, ts, palette=t.figure_palette())
    try:
        assert matplotlib.colors.to_hex(fig.get_facecolor()) == t.plot_bg
    finally:
        plt.close(fig)


def test_default_figure_is_unchanged_without_a_palette(tileset_and_grid):
    """The report, API and experiments call render_floor_plan with no palette; it must stay the old light figure."""
    import matplotlib.pyplot as plt
    from visualize import render_floor_plan
    ts, grid = tileset_and_grid
    fig = render_floor_plan(grid, ts)
    try:
        assert matplotlib.colors.to_hex(fig.get_facecolor()) == "#ffffff"
    finally:
        plt.close(fig)


def test_themed_figure_scales_text_for_wide_plans():
    from visualize import _ui_scale
    assert _ui_scale(4) == 1.0 and _ui_scale(30) > 3.0


def test_app_starts_dark_and_the_picker_switches_theme():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    picker = next(s for s in at.selectbox if s.label == "Theme")
    assert picker.value == DEFAULT_THEME
    assert any("color-scheme: dark" in m.value for m in at.markdown)
    picker.select("Ivory Sage").run()
    assert not at.exception
    assert any("color-scheme: light" in m.value for m in at.markdown)
    assert at.session_state["theme_name"] == "Ivory Sage"


def test_code_blocks_follow_the_theme():
    """The share code sits in st.code, which Streamlit paints with its own dark colours unless overridden."""
    for t in THEMES.values():
        css = theme_css(t)
        assert 'data-testid="stCode"' in css and t.panel_alt in css
