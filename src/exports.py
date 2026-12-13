"""Export a generated building as SVG (one floor) or JSON (the whole building).

SVG comes straight from the matplotlib figure, so it keeps the theme, labels and the schematic notice. JSON is a
plain description for other tools: per floor the tile ids, the room type of every cell, and the rooms
(type, cell list, bounding box, area), plus the request, seed, share code and the notice that the plan is schematic.

No Streamlit here.
"""

import io
import json
from typing import Dict, List, Optional

from floorplan import FloorPlan
from visualize import SCHEMATIC_NOTICE

SCHEMA = "nwfc-floorplan/1"


def figure_to_svg(fig) -> bytes:
    """The figure as an SVG document (text stays as text, so it can be edited in a vector program)."""
    buf = io.BytesIO()
    with _text_as_text():
        fig.savefig(buf, format="svg", bbox_inches="tight", facecolor=fig.get_facecolor())
    return buf.getvalue()


class _text_as_text:
    """Keep glyphs as <text> in SVG instead of outlining them (smaller files, editable labels)."""

    def __enter__(self):
        import matplotlib
        self._old = matplotlib.rcParams["svg.fonttype"]
        matplotlib.rcParams["svg.fonttype"] = "none"

    def __exit__(self, *exc):
        import matplotlib
        matplotlib.rcParams["svg.fonttype"] = self._old


def floor_to_dict(grid, tileset, floor_number: int, tile_size_m: Optional[float] = None) -> dict:
    """One floor: its size, tile ids, per-cell room types and rooms (area in cells, and in m2 if a scale is given)."""
    plan = FloorPlan.from_grid(grid, tileset, floor_number)
    rooms = []
    for room in plan.rooms:
        r0, r1, c0, c1 = room.bbox
        entry = {"id": room.id, "type": room.type, "area_cells": room.area, "bbox": [r0, r1, c0, c1],
                 "rectangular": room.is_rectangular, "cells": [list(cell) for cell in sorted(room.cells)]}
        if tile_size_m:
            entry["area_m2"] = round(room.area * tile_size_m ** 2, 2)
        rooms.append(entry)
    return {
        "floor_number": floor_number,
        "rows": len(grid),
        "cols": len(grid[0]) if grid else 0,
        "tiles": [list(row) for row in grid],
        "room_types": [[tileset.tiles[t].room_type for t in row] for row in grid],
        "rooms": rooms,
        "connections": [{"kind": c.kind, "rooms": [c.room_a, c.room_b]} for c in plan.connections],
    }


def building_to_dict(floors: List[dict], tileset, request: dict, seed: int, code: Optional[str] = None,
                     tile_size_m: Optional[float] = None, checks: Optional[dict] = None) -> dict:
    """The whole building. ``floors`` is a list of ``{"floor_number": int, "grid": grid}``."""
    return {
        "schema": SCHEMA,
        "notice": SCHEMATIC_NOTICE,
        "request": request,
        "seed": seed,
        "share_code": code,
        "tile_size_m": tile_size_m,
        "checks": checks,
        "floors": [floor_to_dict(f["grid"], tileset, f["floor_number"], tile_size_m) for f in floors],
    }


def to_json_bytes(data: dict) -> bytes:
    return json.dumps(data, indent=1).encode("utf-8")
