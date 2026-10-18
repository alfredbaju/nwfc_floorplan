"""How different two generated buildings are, and a record of those already shown.

A layout is a room-type grid per floor. The distance between two buildings
is the share of tile cells whose room type differs, averaged over floors,
taking the best of the four mirror images (a mirrored layout is the same
layout, drawn the other way round); the same mirror applies to every floor,
since the staircase must stay put. 0 means identical, 1 entirely different.
Buildings of different grid sizes are treated as entirely different.

    layout_distance(sig_a, sig_b) >= 0.10    # "differs by at least 10% of the plan"

`LayoutHistory` keeps the signatures already returned for a request, so
repeated requests can refuse to hand back a layout they have already given.
"""

from __future__ import annotations

import threading
from typing import Dict, List, Sequence, Tuple

Signature = Tuple[Tuple[Tuple[str, ...], ...], ...]   # floors -> rows -> room type per cell

DEFAULT_MIN_DISTANCE = 0.10
HISTORY_LIMIT = 500


def signature(plans) -> Signature:
    """Room-type grid per floor, from FloorPlan objects."""
    out = []
    for plan in plans:
        grid = [[""] * plan.cols for _ in range(plan.rows)]
        for room in plan.rooms:
            for r, c in room.cells:
                grid[r][c] = room.type
        out.append(tuple(tuple(row) for row in grid))
    return tuple(out)


def _mirror(grid, flip_rows: bool, flip_cols: bool):
    g = grid[::-1] if flip_rows else grid
    return tuple(row[::-1] for row in g) if flip_cols else g


def layout_distance(a: Signature, b: Signature) -> float:
    """Share of cells that differ, over floors, minimised over the mirror images."""
    if len(a) != len(b) or any(len(fa) != len(fb) or len(fa[0]) != len(fb[0]) for fa, fb in zip(a, b)):
        return 1.0
    best = 1.0
    for flip_rows in (False, True):
        for flip_cols in (False, True):
            total = cells = 0
            for fa, fb in zip(a, b):
                fb = _mirror(fb, flip_rows, flip_cols)
                for ra, rb in zip(fa, fb):
                    total += sum(x != y for x, y in zip(ra, rb))
                    cells += len(ra)
            best = min(best, total / cells if cells else 0.0)
    return best


def nearest_distance(sig: Signature, others: Sequence[Signature]) -> float:
    """Distance to the closest of `others` (1.0 when there are none)."""
    return min((layout_distance(sig, o) for o in others), default=1.0)


class LayoutHistory:
    """Signatures already returned, per request key. Thread-safe; bounded."""

    def __init__(self, limit: int = HISTORY_LIMIT):
        self._limit = limit
        self._items: Dict[object, List[Signature]] = {}
        self._lock = threading.Lock()

    def get(self, key) -> List[Signature]:
        with self._lock:
            return list(self._items.get(key, ()))

    def add(self, key, sig: Signature) -> None:
        with self._lock:
            items = self._items.setdefault(key, [])
            items.append(sig)
            del items[:-self._limit]

    def clear(self, key=None) -> None:
        with self._lock:
            if key is None:
                self._items.clear()
            else:
                self._items.pop(key, None)
