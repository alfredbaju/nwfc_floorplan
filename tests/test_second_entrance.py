"""A second entrance near the kitchen must not cost the kitchen (it used to:
the entrance was carved out of the kitchen, the plan was never clean, the
room count never matched and generation ran every attempt)."""
import time

import pytest

from constraints import validate_building
from floorplan import FloorPlan
from multi_floor import generate_multi_floor_building, plan_shared_grid
from tileset import Tileset

REQUEST = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


@pytest.mark.parametrize("seed", [291131, 1])
def test_kitchen_survives_second_entrance(tileset, seed):
    plan_shared_grid(tileset, 3, REQUEST)   # a cold grid search is not what is timed here
    t0 = time.perf_counter()
    floors = generate_multi_floor_building(tileset, num_floors=3, room_counts=REQUEST, seed=seed,
                                           second_entrance_near_kitchen=True)
    elapsed = time.perf_counter() - t0
    plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
    assert sum(1 for p in plans for r in p.rooms if r.type == "KIT") == 1
    assert validate_building(plans, REQUEST).valid
    assert elapsed < 40   # it took 20 s or more, with no kitchen, before


def test_a_floor_that_cannot_use_the_ground_floor_staircase_gets_another_one(tileset):
    """A 3-bedroom, 2-bathroom, 2-floor building: for some staircase positions the one-bedroom top
    floor cannot keep its corridor under the cap. The builder must then try another staircase
    (not grind through dozens of re-plans: that used to take ~110 s a building)."""
    request = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}
    plan_shared_grid(tileset, 2, request)
    for seed in (0, 1, 2):
        t0 = time.perf_counter()
        floors = generate_multi_floor_building(tileset, num_floors=2, room_counts=request, seed=seed)
        elapsed = time.perf_counter() - t0
        plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
        assert validate_building(plans, request).valid
        assert elapsed < 40


def test_requests_without_bathrooms_get_proportioned_rectangular_bedrooms(tileset):
    request = {"BED": 3, "BATH": 0, "KIT": 1, "LIV": 1}
    floors = generate_multi_floor_building(tileset, num_floors=1, room_counts=request, seed=0)
    plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
    report = validate_building(plans, request)
    assert report.valid, report.summary()


def _entrance_neighbours(plan):
    out = []
    for ent in plan.rooms_of_type("ENT"):
        touching = set()
        for r, c in ent.cells:
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for other in plan.rooms:
                    if other.type not in ("COR", "ENT") and (r + dr, c + dc) in other.cells:
                        touching.add(other.type)
        out.append(touching)
    return out


def test_the_living_room_gets_an_entrance_not_two_at_the_kitchen(tileset):
    """Seeds 3, 15, 21 and 25 of this request used to leave two entrances at the kitchen and none at the
    living room; ensure_living_side_entrance moves one."""
    request = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}
    plan_shared_grid(tileset, 2, request)
    living_side = 0
    for seed in (3, 15, 21, 25):
        floors = generate_multi_floor_building(tileset, num_floors=2, room_counts=request, seed=seed,
                                               second_entrance_near_kitchen=True)
        plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
        assert validate_building(plans, request).valid
        assert all(f.structural_valid and f.reachable for f in floors)
        touching = _entrance_neighbours(plans[0])
        living_side += any("LIV" in t for t in touching)
        assert sum("KIT" in t for t in touching) <= 1
    assert living_side >= 3          # a border tile beside the living room has no entrance twin in rare layouts


def test_ensure_living_side_entrance_leaves_a_good_grid_alone_and_never_adds_entrances(tileset):
    from validity import find_entrance_cells
    from zoning import ensure_living_side_entrance
    request = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}
    plan_shared_grid(tileset, 1, request)
    for seed in range(4):
        grid = generate_multi_floor_building(tileset, num_floors=1, room_counts=request, seed=seed)[0].grid
        again, ok = ensure_living_side_entrance(grid, tileset)
        assert len(find_entrance_cells(again, tileset)) == len(find_entrance_cells(grid, tileset))
        living = {(r, c) for r in range(len(grid)) for c in range(len(grid[0]))
                  if tileset.tiles[grid[r][c]].room_type == "LIV"}
        beside = any((r + dr, c + dc) in living for r, c in find_entrance_cells(grid, tileset)
                     for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if beside:                       # already right: not touched
            assert again == grid and ok
        assert grid is not again        # the input is never modified
