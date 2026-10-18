"""Structured floor-plan representation.

The generator works on a grid of tile ids. That is the right shape for WFC
but a poor one for asking questions about a *plan*: how many bedrooms are
there, which rooms touch, which are joined by a door, is every room
reachable. `FloorPlan` is that view of a finished grid: rooms (contiguous
cells of one room type), the doors/openings between them, a physical
adjacency graph (rooms that share a boundary) and a connection graph (rooms
joined by a door or opening).

Nothing here generates anything and nothing here knows about the layout
rules; see constraints.py for those. Windows are not modelled because the
tileset has no window tiles.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

Cell = Tuple[int, int]

# Edge codes that can be walked through (same set validity.py uses).
TRAVERSABLE_EDGES = frozenset({"D", "O", "C"})
CORRIDOR_TYPES = ("COR", "ENT")
_DIRS = {"n": (-1, 0), "s": (1, 0), "w": (0, -1), "e": (0, 1)}


@dataclass(frozen=True)
class Room:
    """One room instance: a contiguous block of cells of a single type."""

    id: int
    type: str
    cells: FrozenSet[Cell]

    @property
    def area(self) -> int:
        return len(self.cells)

    @property
    def bbox(self) -> Tuple[int, int, int, int]:
        """(min_row, max_row, min_col, max_col), inclusive."""
        rows = [r for r, _ in self.cells]
        cols = [c for _, c in self.cells]
        return min(rows), max(rows), min(cols), max(cols)

    @property
    def height(self) -> int:
        r0, r1, _, _ = self.bbox
        return r1 - r0 + 1

    @property
    def width(self) -> int:
        _, _, c0, c1 = self.bbox
        return c1 - c0 + 1

    @property
    def is_rectangular(self) -> bool:
        return self.area == self.height * self.width

    @property
    def aspect_ratio(self) -> float:
        """Short side over long side of the bounding box (1.0 = square)."""
        return min(self.height, self.width) / max(self.height, self.width)

    def touches_edge(self, rows: int, cols: int) -> bool:
        return any(r in (0, rows - 1) or c in (0, cols - 1) for r, c in self.cells)


@dataclass(frozen=True)
class Connection:
    """A walkable edge between two cells that belong to different rooms.

    kind is the edge code: "D" door, "O" open edge (archway), "C" corridor
    link. Walls are not connections."""

    kind: str
    cell_a: Cell
    cell_b: Cell
    room_a: int
    room_b: int


@dataclass
class FloorPlan:
    rows: int
    cols: int
    rooms: Tuple[Room, ...]
    connections: Tuple[Connection, ...] = ()
    floor_number: Optional[int] = None
    has_connections: bool = False  # False for plans built from room types only
    _room_of_cell: Dict[Cell, int] = field(default_factory=dict, repr=False)

    # ---- construction -------------------------------------------------

    @classmethod
    def from_type_grid(cls, types: Sequence[Sequence[str]], floor_number: Optional[int] = None) -> "FloorPlan":
        """Build a plan from a 2-D grid of room-type names (no doors or
        openings are known, so connection-based checks are skipped)."""
        rooms, room_of_cell = _find_rooms(types)
        return cls(len(types), len(types[0]), tuple(rooms), (), floor_number, False, room_of_cell)

    @classmethod
    def from_grid(cls, tile_id_grid, tileset, floor_number: Optional[int] = None) -> "FloorPlan":
        """Build a plan from a generated tile-id grid."""
        types = [[tileset.tiles[t].room_type for t in row] for row in tile_id_grid]
        rooms, room_of_cell = _find_rooms(types)
        connections: List[Connection] = []
        rows, cols = len(types), len(types[0])
        for r in range(rows):
            for c in range(cols):
                tile = tileset.tiles[tile_id_grid[r][c]]
                for direction in ("s", "e"):  # each shared edge once
                    dr, dc = _DIRS[direction]
                    nr, nc = r + dr, c + dc
                    if nr >= rows or nc >= cols:
                        continue
                    a, b = room_of_cell[(r, c)], room_of_cell[(nr, nc)]
                    if a == b:
                        continue
                    edge = tile.edge(direction)
                    if edge in TRAVERSABLE_EDGES:
                        connections.append(Connection(edge, (r, c), (nr, nc), a, b))
        return cls(rows, cols, tuple(rooms), tuple(connections), floor_number, True, room_of_cell)

    # ---- queries ------------------------------------------------------

    @property
    def total_cells(self) -> int:
        return self.rows * self.cols

    def room(self, room_id: int) -> Room:
        return self.rooms[room_id]

    def rooms_of_type(self, *types: str) -> List[Room]:
        return [room for room in self.rooms if room.type in types]

    def room_counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for room in self.rooms:
            counts[room.type] = counts.get(room.type, 0) + 1
        return counts

    def cells_of_type(self, *types: str) -> Set[Cell]:
        return {cell for room in self.rooms if room.type in types for cell in room.cells}

    def type_at(self, cell: Cell) -> str:
        return self.rooms[self._room_of_cell[cell]].type

    def share_of(self, *types: str) -> float:
        """Share of the whole grid covered by the given room types."""
        return len(self.cells_of_type(*types)) / self.total_cells

    def corridor_cells(self) -> Set[Cell]:
        """Corridor and entrance cells together: the corridor network."""
        return self.cells_of_type(*CORRIDOR_TYPES)

    # ---- graphs -------------------------------------------------------

    def adjacency(self) -> Dict[int, FrozenSet[int]]:
        """Physical adjacency: rooms that share at least one cell edge."""
        neighbours: Dict[int, Set[int]] = {room.id: set() for room in self.rooms}
        for (r, c), a in self._room_of_cell.items():
            for dr, dc in ((1, 0), (0, 1)):
                other = self._room_of_cell.get((r + dr, c + dc))
                if other is not None and other != a:
                    neighbours[a].add(other)
                    neighbours[other].add(a)
        return {k: frozenset(v) for k, v in neighbours.items()}

    def connection_graph(self) -> Dict[int, FrozenSet[int]]:
        """Rooms joined by a door, opening or corridor link."""
        neighbours: Dict[int, Set[int]] = {room.id: set() for room in self.rooms}
        for con in self.connections:
            neighbours[con.room_a].add(con.room_b)
            neighbours[con.room_b].add(con.room_a)
        return {k: frozenset(v) for k, v in neighbours.items()}

    def doors_of(self, room_id: int, kinds: Iterable[str] = ("D",)) -> List[Connection]:
        kinds = set(kinds)
        return [c for c in self.connections if c.kind in kinds and room_id in (c.room_a, c.room_b)]

    def reachable_from(self, start_ids: Iterable[int]) -> Set[int]:
        """Room ids reachable from the starting rooms through connections."""
        graph = self.connection_graph()
        seen = set(start_ids)
        queue = deque(seen)
        while queue:
            current = queue.popleft()
            for nxt in graph.get(current, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return seen

    # ---- export -------------------------------------------------------

    def to_dict(self) -> dict:
        """JSON-serialisable summary (for logging, the future API, datasets)."""
        adjacency = self.adjacency()
        return {
            "floor_number": self.floor_number,
            "rows": self.rows,
            "cols": self.cols,
            "rooms": [
                {
                    "id": room.id,
                    "type": room.type,
                    "area": room.area,
                    "bbox": list(room.bbox),
                    "rectangular": room.is_rectangular,
                    "adjacent_to": sorted(adjacency[room.id]),
                }
                for room in self.rooms
            ],
            "connections": [
                {"kind": c.kind, "rooms": [c.room_a, c.room_b], "cells": [list(c.cell_a), list(c.cell_b)]}
                for c in self.connections
            ],
        }


def _find_rooms(types: Sequence[Sequence[str]]) -> Tuple[List[Room], Dict[Cell, int]]:
    """Group cells into rooms: 4-connected cells of the same type."""
    rows, cols = len(types), len(types[0])
    room_of_cell: Dict[Cell, int] = {}
    rooms: List[Room] = []
    for r in range(rows):
        for c in range(cols):
            if (r, c) in room_of_cell:
                continue
            room_type = types[r][c]
            room_id = len(rooms)
            members = {(r, c)}
            room_of_cell[(r, c)] = room_id
            stack = [(r, c)]
            while stack:
                cr, cc = stack.pop()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in room_of_cell \
                            and types[nr][nc] == room_type:
                        room_of_cell[(nr, nc)] = room_id
                        members.add((nr, nc))
                        stack.append((nr, nc))
            rooms.append(Room(room_id, room_type, frozenset(members)))
    return rooms, room_of_cell
