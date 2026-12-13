"""One doorway per room: close the doors a room does not need.

`room_connections.enforce_room_connection_rules` gives every room exactly one
connection, but the connectivity repair that runs after it opens walls again
wherever something became unreachable, and often leaves a bathroom with a
corridor door next to its ensuite door, or a bedroom with a second corridor
door. This pass runs last. For each bedroom, bathroom, kitchen and balcony it
lists the doorways beyond the one the room needs and closes each one only if
every cell that could be reached before can still be reached. A door that
turns out to be the only link to something is kept (reachability is a hard
rule, one door per room is a soft one).

What a room needs:
  * bathroom: its ensuite bedroom (a corridor door only if no bedroom is attached)
  * bedroom: one corridor door; its ensuite bathroom and balcony are extra
  * kitchen: one opening (to the corridor, or the second entrance)
  * balcony: one opening (living room, else bedroom, else corridor)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

from floorplan import FloorPlan
from validity import check_reachability
from wall_cleanup import _find_edge_substitute

TRIMMED_TYPES = ("BED", "BATH", "KIT", "BALC")

# neighbour types, most wanted first, that a room keeps as its one doorway
_KEEP_ORDER = {
    "BATH": ("BED", "COR", "ENT"),
    "BED": ("COR", "ENT"),
    "KIT": ("COR", "ENT", "LIV"),
    "BALC": ("LIV", "BED", "COR"),
}
# neighbours that never count against a room (the other side's own pass decides)
_EXEMPT = {"BED": ("BATH", "BALC"), "BATH": (), "KIT": (), "BALC": ()}

_DIRECTION_OF = {(1, 0): "s", (0, 1): "e", (-1, 0): "n", (0, -1): "w"}
_OPPOSITE = {"n": "s", "s": "n", "e": "w", "w": "e"}


def _unreachable(grid, tileset) -> set:
    """Cells that cannot be walked to from the entrance (ground floor) or the staircase (upper floors),
    by the same cell-level check the generator uses. Room-level reachability is too coarse here: a
    large room can be split inside by walls, each part served by a different doorway."""
    entrances = [(r, c) for r, row in enumerate(grid) for c, tid in enumerate(row)
                 if tileset.tiles[tid].room_type == "ENT"]
    if not entrances:
        entrances = [(r, c) for r, row in enumerate(grid) for c, tid in enumerate(row)
                     if tileset.tiles[tid].room_type == "STAIR"]
    _, unreachable, _, _ = check_reachability(grid, tileset, entrance_cells=entrances or None)
    return set(unreachable)


def _edges_of(plan: FloorPlan, room_id: int) -> Dict[int, list]:
    """Doorway cells of one room, grouped by the room on the other side."""
    out = defaultdict(list)
    members = set(plan.room(room_id).cells)
    for con in plan.connections:
        if con.room_a == room_id:
            own, other, other_id = con.cell_a, con.cell_b, con.room_b
        elif con.room_b == room_id:
            own, other, other_id = con.cell_b, con.cell_a, con.room_a
        else:
            continue
        if own in members:
            out[other_id].append((own, other))
    return out


def _extras(plan: FloorPlan, room) -> list:
    """The doorways (own cell, other cell) this room does not need."""
    by_room = _edges_of(plan, room.id)
    if not by_room:
        return []
    exempt = _EXEMPT[room.type]
    candidates = {rid: edges for rid, edges in by_room.items() if plan.room(rid).type not in exempt}
    if not candidates:
        return []
    keep_id = None
    for wanted in _KEEP_ORDER[room.type]:
        ids = sorted(rid for rid in candidates if plan.room(rid).type == wanted)
        if ids:
            keep_id = ids[0]
            break
    if keep_id is None:
        keep_id = sorted(candidates)[0]
    extras = []
    for rid, edges in sorted(candidates.items()):
        extras += sorted(edges)[1:] if rid == keep_id else sorted(edges)
    return extras


def _close(grid, tileset, own, other) -> bool:
    """Replace the two tiles either side of a doorway with wall versions; False if no such tiles exist."""
    (r, c), (nr, nc) = own, other
    direction = _DIRECTION_OF[(nr - r, nc - c)]
    new_self = _find_edge_substitute(tileset, grid[r][c], direction, "W")
    new_other = _find_edge_substitute(tileset, grid[nr][nc], _OPPOSITE[direction], "W")
    if new_self is None or new_other is None or (new_self == grid[r][c] and new_other == grid[nr][nc]):
        return False
    grid[r][c], grid[nr][nc] = new_self, new_other
    return True


def trim_extra_doors(tile_id_grid, tileset, max_passes: int = 3) -> Tuple[list, int]:
    """Close each redundant doorway that is not needed for reachability.
    Returns (grid, doorways closed). Never mutates the input grid."""
    grid = [row[:] for row in tile_id_grid]
    closed = 0
    for _ in range(max_passes):
        plan = FloorPlan.from_grid(grid, tileset)
        cut_off = _unreachable(grid, tileset)
        progress = 0
        for room in plan.rooms:
            if room.type not in TRIMMED_TYPES:
                continue
            for own, other in _extras(plan, room):
                trial = [row[:] for row in grid]
                if not _close(trial, tileset, own, other):
                    continue
                if not _unreachable(trial, tileset) <= cut_off:
                    continue
                grid, plan = trial, FloorPlan.from_grid(trial, tileset)
                progress += 1
        closed += progress
        if not progress:
            break
    return grid, closed
