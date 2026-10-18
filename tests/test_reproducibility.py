"""Same seed, same layout: the property benchmarks and parallel generation
depend on."""
import hashlib
import random

import pytest

from multi_floor import generate_multi_floor_building
from tileset import Tileset

ROOM_COUNTS = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


def _fingerprint(tileset, seed):
    floors = generate_multi_floor_building(tileset, num_floors=1, room_counts=ROOM_COUNTS, seed=seed)
    return hashlib.md5(repr([f.grid for f in floors]).encode()).hexdigest()


def test_same_seed_gives_same_layout(tileset):
    assert _fingerprint(tileset, 1) == _fingerprint(tileset, 1)


def test_different_seeds_give_different_layouts(tileset):
    assert len({_fingerprint(tileset, s) for s in (1, 2, 3)}) == 3


def test_result_does_not_depend_on_call_order_or_global_random_state(tileset):
    first = _fingerprint(tileset, 2)
    _fingerprint(tileset, 5)
    random.seed(12345)
    assert _fingerprint(tileset, 2) == first
