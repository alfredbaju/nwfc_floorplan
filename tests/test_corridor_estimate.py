"""The corridor-share estimate is computed from the macro plan with the
solver's own boundary-ownership rules, so it must equal the real share in the
tile grid the solver produces. The generator's corridor cap relies on that."""
import random

import pytest

import zoning
from tileset import Tileset


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


@pytest.mark.parametrize("counts", [
    {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1},
    {"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1},
])
@pytest.mark.parametrize("flip", [None, (True, False), (True, True)])
def test_estimate_equals_actual_tile_share(tileset, counts, flip):
    A, B = zoning.compute_grid_size_for_rooms(counts)
    random.seed(3)
    grid, plan, _, matched = zoning.solve_zoned_with_exact_counts(
        tileset, A=A, B=B, C=4, room_counts=counts, flip=flip)
    assert matched
    cells = [tileset.tiles[t].room_type for row in grid for t in row]
    actual = sum(1 for t in cells if t in ("COR", "ENT")) / len(cells)
    assert zoning.estimated_tile_corridor_share(plan, A, B) == pytest.approx(actual, abs=1e-9)


def test_accepted_plans_respect_the_corridor_cap(tileset):
    counts = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}
    A, B = zoning.compute_grid_size_for_rooms(counts)
    for seed in range(4):
        random.seed(seed)
        _, plan, _, _ = zoning.solve_zoned_with_exact_counts(tileset, A=A, B=B, C=4, room_counts=counts)
        assert zoning.estimated_tile_corridor_share(plan, A, B) <= 0.24
