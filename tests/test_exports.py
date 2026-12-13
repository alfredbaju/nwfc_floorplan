"""SVG and JSON exports, and room areas on the rendered plan."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from exports import SCHEMA, building_to_dict, figure_to_svg, floor_to_dict, to_json_bytes
from multi_floor import generate_multi_floor_building
from themes import get_theme, DEFAULT_THEME
from tileset import Tileset
from visualize import SCHEMATIC_NOTICE, render_floor_plan

TILESET = os.path.join(os.path.dirname(__file__), "..", "data", "tileset_core.json")


@pytest.fixture(scope="module")
def building():
    ts = Tileset.load(TILESET)
    floors = generate_multi_floor_building(ts, num_floors=2, room_counts={"BED": 2, "BATH": 2, "KIT": 1, "LIV": 1},
                                           C=4, enforce_layer2=True, context_scorer=None, seed=11)
    return ts, floors


def test_svg_is_a_vector_document_with_text_labels(building):
    ts, floors = building
    fig = render_floor_plan(floors[0].grid, ts, title="Floor 1", palette=get_theme(DEFAULT_THEME).figure_palette())
    try:
        svg = figure_to_svg(fig)
    finally:
        plt.close(fig)
    text = svg.decode("utf-8")
    assert "<svg" in text and "</svg>" in text
    assert "<text" in text and "Floor 1" in text   # text stays text, not outlined glyphs
    import matplotlib
    assert matplotlib.rcParams["svg.fonttype"] != "none"   # the setting is restored


def test_floor_dict_describes_rooms_with_areas(building):
    ts, floors = building
    d = floor_to_dict(floors[0].grid, ts, 1, tile_size_m=0.5)
    assert d["rows"] == len(floors[0].grid) and d["cols"] == len(floors[0].grid[0])
    assert len(d["tiles"]) == d["rows"] and len(d["room_types"][0]) == d["cols"]
    assert d["rooms"]
    for room in d["rooms"]:
        assert room["area_cells"] == len(room["cells"])
        assert room["area_m2"] == pytest.approx(room["area_cells"] * 0.25)
    types = {r["type"] for r in d["rooms"]}
    assert {"BED", "BATH", "KIT", "LIV"} <= types
    assert "area_m2" not in floor_to_dict(floors[0].grid, ts, 1)["rooms"][0]


def test_building_json_round_trips_and_carries_the_notice(building):
    ts, floors = building
    data = building_to_dict([{"floor_number": f.floor_number, "grid": f.grid} for f in floors], ts,
                            request={"floors": 2}, seed=11, code="NWFC1-x", tile_size_m=0.3,
                            checks={"hard_rules_broken": 0})
    back = json.loads(to_json_bytes(data))
    assert back["schema"] == SCHEMA and back["notice"] == SCHEMATIC_NOTICE
    assert back["seed"] == 11 and back["share_code"] == "NWFC1-x" and len(back["floors"]) == 2
    assert back["floors"][1]["floor_number"] == 2
    assert back["floors"][0]["tiles"] == [list(r) for r in floors[0].grid]


def test_room_areas_appear_on_the_plan_only_when_a_tile_size_is_given(building):
    ts, floors = building
    plain = render_floor_plan(floors[0].grid, ts)
    sized = render_floor_plan(floors[0].grid, ts, tile_size_m=0.5)
    try:
        def labels(fig):
            return [t.get_text() for t in fig.axes[0].texts]
        assert not any("m²" in t for t in labels(plain))
        areas = [t for t in labels(sized) if "m²" in t]
        assert areas, labels(sized)
        assert all(t.split("\n")[1].replace(" m²", "").replace(".", "", 1).isdigit() for t in areas)
    finally:
        plt.close(plain)
        plt.close(sized)


def test_every_room_label_sits_on_a_cell_of_its_own_room(building):
    """A bent corridor's centroid used to fall inside the living room, so "Corridor" was printed over it."""
    from visualize import ROOM_LABELS
    ts, floors = building
    for floor in floors:
        grid = floor.grid
        rows = len(grid)
        fig = render_floor_plan(grid, ts, tile_size_m=0.3)
        try:
            checked = 0
            for text in fig.axes[0].texts:
                name = text.get_text().split("\n")[0]
                wanted = {k for k, v in ROOM_LABELS.items() if v == name}
                if not wanted:
                    continue
                x, y = text.get_position()
                r, c = rows - 1 - int(y), int(x)
                assert ts.tiles[grid[r][c]].room_type in wanted, (name, r, c)
                checked += 1
            assert checked >= 5
        finally:
            plt.close(fig)


def test_label_cell_is_inside_an_l_shaped_room():
    from visualize import _label_cell
    cells = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (2, 3)]   # an L: its centroid cell (1, 1) is not part of it
    assert _label_cell(cells) in cells
    block = [(r, c) for r in range(5) for c in range(7)]
    assert _label_cell(block) == (2, 3)                         # a rectangle keeps its centre
