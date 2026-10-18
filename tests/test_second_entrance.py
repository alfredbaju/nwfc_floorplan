"""A second entrance near the kitchen must not cost the kitchen (it used to:
the entrance was carved out of the kitchen, the plan was never clean, the
room count never matched and generation ran every attempt)."""
import time

import pytest

from constraints import validate_building
from floorplan import FloorPlan
from multi_floor import generate_multi_floor_building
from tileset import Tileset

REQUEST = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


@pytest.mark.parametrize("seed", [291131, 1])
def test_kitchen_survives_second_entrance(tileset, seed):
    t0 = time.perf_counter()
    floors = generate_multi_floor_building(tileset, num_floors=3, room_counts=REQUEST, seed=seed,
                                           second_entrance_near_kitchen=True)
    elapsed = time.perf_counter() - t0
    plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
    assert sum(1 for p in plans for r in p.rooms if r.type == "KIT") == 1
    assert validate_building(plans, REQUEST).valid
    assert elapsed < 40   # it took 20 s or more, with no kitchen, before
