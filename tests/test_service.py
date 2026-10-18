"""Parallel candidate generation and ranking."""
import json

import pytest

from service import generate_best, generate_candidates
from tileset import Tileset

COUNTS = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


@pytest.fixture(scope="module")
def candidates(tileset):
    return generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=6, seed=10, workers=4)


def test_returns_all_candidates_ranked_best_first(candidates):
    assert len(candidates) == 6
    assert [c.rank_key for c in candidates] == sorted(c.rank_key for c in candidates)
    assert {c.seed for c in candidates} == set(range(10, 16))
    assert all(c.report.valid for c in candidates)


def test_parallel_matches_sequential(tileset, candidates):
    sequential = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=6, seed=10, workers=1)
    assert [c.seed for c in sequential] == [c.seed for c in candidates]
    assert [c.floors[0].grid for c in sequential] == [c.floors[0].grid for c in candidates]


def test_candidate_is_reproducible_from_its_seed(tileset, candidates):
    from multi_floor import generate_multi_floor_building
    best = candidates[0]
    again = generate_multi_floor_building(tileset, num_floors=1, room_counts=COUNTS, seed=best.seed)
    assert again[0].grid == best.floors[0].grid


def test_generate_best_top_k(tileset):
    top = generate_best(tileset, COUNTS, num_floors=1, n_candidates=4, seed=0, top_k=2, workers=2)
    assert len(top) == 2 and top[0].rank_key <= top[1].rank_key


def test_to_dict_is_json_serialisable(candidates):
    d = candidates[0].to_dict()
    json.dumps(d)
    assert d["valid"] is True and d["floors"][0]["room_types"] and d["floors"][0]["rooms"]



def test_distinct_candidates_are_far_apart_and_known_layouts_are_avoided(tileset):
    import diversity
    got = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=6, seed=10, workers=4, min_distance=0.1)
    assert got
    sigs = [c.signature for c in got]
    for i, a in enumerate(sigs):
        for b in sigs[i + 1:]:
            assert diversity.layout_distance(a, b) >= 0.1
    # asking again with those layouts as history returns none of them (or anything close)
    again = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=6, seed=10, workers=4,
                                min_distance=0.1, known=sigs, want=2)
    for c in again:
        assert diversity.nearest_distance(c.signature, sigs) >= 0.1


def test_min_distance_zero_keeps_every_candidate(candidates):
    assert len(candidates) == 6
