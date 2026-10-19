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


def test_tile_shares_cover_the_whole_floor_and_corridor_is_their_sum():
    rng = random.Random(4)
    types = ["BED", "BATH", "KIT", "LIV", "CORRIDOR", "CORRIDOR", "CORRIDOR_ENTRANCE", "STAIR"]
    plan = {(a, b): rng.choice(types) for a in range(6) for b in range(7)}
    shares = zoning.estimated_tile_shares(plan, 6, 7)
    assert sum(shares.values()) == pytest.approx(1.0)
    corridor = shares.get("CORRIDOR", 0) + shares.get("CORRIDOR_ENTRANCE", 0)
    assert zoning.estimated_tile_corridor_share(plan, 6, 7) == pytest.approx(corridor)


@pytest.mark.parametrize("counts, grid", [
    ({"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}, (9, 10)),
    ({"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}, (9, 10)),
])
def test_estimated_kitchen_and_bedroom_shares_equal_actual(tileset, counts, grid):
    from floorplan import FloorPlan
    A, B = grid
    random.seed(5)
    tile_grid, plan, _, matched = zoning.solve_zoned_with_exact_counts(tileset, A=A, B=B, C=4, room_counts=counts)
    assert matched
    actual = FloorPlan.from_grid(tile_grid, tileset, 1)
    shares = zoning.estimated_tile_shares(plan, A, B)
    for planned, kind in (("KIT", "KIT"), ("BED", "BED"), ("BATH", "BATH"), ("LIV", "LIV")):
        assert shares.get(planned, 0.0) == pytest.approx(actual.share_of(kind), abs=1e-9)


def test_share_rules_balancing_and_edge_count_helpers():
    # bedrooms are the smallest rectangles reaching the target; kitchen and living are capped
    sizes = zoning._balance_sizes({"BED": 12, "BATH": 4, "KIT": 16, "LIV": 58}, {"BED": 2, "KIT": 1, "LIV": 1}, 10, 11)
    assert sizes["KIT"] <= int(zoning.KITCHEN_TARGET_SHARE * 110)
    assert sizes["LIV"] <= int(zoning.LIVING_MAX_SHARE * 110)
    assert sizes["BED"] >= 4 and sizes["BATH"] <= int(0.4 * sizes["BED"])
    # share problems: a kitchen over its cap, bedrooms under their minimum
    kitchen_heavy = {(r, c): "KIT" if r < 2 else "BED" for r in range(4) for c in range(4)}
    assert zoning._share_problems(kitchen_heavy, 4, 4) == 1          # kitchen too big, bedrooms fine
    assert zoning._share_problems({(0, 0): "KIT", (0, 1): "KIT", (1, 0): "KIT", (1, 1): "BED"}, 2, 2) == 2
    assert zoning._share_problems({(0, 0): "BED", (0, 1): "CORRIDOR"}, 1, 2) == 0
    mostly_corridor = {(a, b): "CORRIDOR" for a in range(6) for b in range(6)}
    mostly_corridor[(0, 0)] = "BED"
    assert zoning._share_problems(mostly_corridor, 6, 6) == 1        # bedrooms under 25%
    # suites along edges: three bedrooms in a row on the top edge
    row = {(0, c): "BED" if c % 2 == 0 else "BATH" for c in range(6)}
    row.update({(r, c): "CORRIDOR" for r in range(1, 3) for c in range(6)})
    assert zoning._max_suites_on_an_edge(row, 3, 6) == 3


def test_bedroom_tile_dimensions_are_predicted_exactly_from_the_plan(tileset):
    """The ratio rule is only ironclad if the plan-level prediction equals the finished floor's bedrooms."""
    from floorplan import FloorPlan
    from multi_floor import plan_shared_grid
    compared = 0
    for counts in ({"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}, {"BED": 4, "BATH": 4, "KIT": 1, "LIV": 1},
                   {"BED": 3, "BATH": 0, "KIT": 1, "LIV": 1}):
        A, B = plan_shared_grid(tileset, 1, counts)
        for seed in range(3):
            random.seed(seed)
            tile_grid, plan, _, _ = zoning.solve_zoned_with_exact_counts(
                tileset, A=A, B=B, C=4, room_counts=dict(counts), flip=(seed % 2 == 0, seed % 3 == 0))
            if not (zoning._plan_is_clean(plan, A, B) and zoning._plan_counts_match(plan, counts)):
                continue
            actual = FloorPlan.from_grid(tile_grid, tileset, 1)
            measured = sorted(tuple(sorted((r.bbox[1] - r.bbox[0] + 1, r.bbox[3] - r.bbox[2] + 1))) for r in actual.rooms_of_type("BED"))
            assert measured == sorted(tuple(sorted(d)) for d in zoning._bedroom_tile_dims(plan))
            compared += 1
    assert compared >= 6


def test_plan_level_ratio_check_follows_the_line_ownership_rule():
    # a 4 x 3 bedroom with a bathroom to its right: 13 x 9 tiles = 1.44 (the bathroom takes a column)
    ok = {(r, c): "BED" for r in range(4) for c in range(3)}
    ok.update({(r, 3): "BATH" for r in range(4)})
    assert list(zoning._bedroom_tile_dims(ok)) == [(13, 9)] and zoning._bedroom_ratios_ok(ok)
    # the same bedroom beside corridor keeps its column: 13 x 10 = 1.3, still fine
    free = {(r, c): "BED" for r in range(4) for c in range(3)}
    free.update({(r, 3): "CORRIDOR" for r in range(4)})
    assert list(zoning._bedroom_tile_dims(free)) == [(13, 10)] and zoning._bedroom_ratios_ok(free)
    # a 3 x 3 bedroom is 10 x 10 (square) with corridor beside it
    square = {(r, c): "BED" for r in range(3) for c in range(3)}
    assert not zoning._bedroom_ratios_ok(square)


def test_baths_on_edge_helper():
    edge = {(0, 0): "BATH", (0, 1): "BED", (1, 1): "BED", (1, 0): "CORRIDOR", (2, 2): "CORRIDOR"}
    assert zoning._baths_on_edge(edge, 3, 3)
    inside = {(1, 1): "BATH", (1, 0): "BED", (0, 0): "CORRIDOR", (2, 2): "CORRIDOR"}
    assert not zoning._baths_on_edge(inside, 3, 3)
    assert zoning._baths_on_edge({(1, 1): "BED"}, 3, 3)          # no bathrooms: nothing to place
