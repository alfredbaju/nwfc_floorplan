"""Parallel candidate generation and ranking."""
import json
from pathlib import Path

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


def test_relax_returns_the_most_different_layout_when_none_is_far_enough(tileset):
    first = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=3, seed=10, workers=2, min_distance=0.1)
    known = [c.signature for c in first]
    strict = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=3, seed=50, workers=2,
                                 min_distance=0.95, known=known, want=1, max_rounds=1)
    assert strict == []                                   # nothing is 95 % different
    stats = {}
    got = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=3, seed=50, workers=2, min_distance=0.95,
                              known=known, want=1, max_rounds=1, relax=True, stats=stats)
    assert len(got) == 1 and 0 < got[0].distance < 0.95 and stats["generated"] >= 1


def test_relax_never_returns_a_layout_identical_to_a_known_one(tileset):
    same = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=2, seed=70, workers=2)
    known = [c.signature for c in same]
    stats = {}
    got = generate_candidates(tileset, COUNTS, num_floors=1, n_candidates=2, seed=70, workers=2, min_distance=0.1,
                              known=known, want=1, max_rounds=1, relax=True, stats=stats)
    assert got == [] and stats["generated"] == 2          # the same seeds give the same layouts: nothing new, nothing repeated


def test_min_distance_zero_keeps_every_candidate(candidates):
    assert len(candidates) == 6


def test_report_rank_key_orders_valid_then_fewer_violations_then_quality():
    from types import SimpleNamespace as NS
    from service import report_rank_key

    def rep(valid, hard, quality):
        floor = NS(hard_violations=[object()] * hard)
        return NS(valid=valid, floors=[floor], building_violations=[], quality_score=quality)

    keys = {
        "valid_low": report_rank_key(rep(True, 0, 60), 0.2),
        "valid_high": report_rank_key(rep(True, 0, 80), 0.3),
        "valid_high_less_corridor": report_rank_key(rep(True, 0, 80), 0.1),
        "invalid_one": report_rank_key(rep(False, 1, 95), 0.1),
        "invalid_three": report_rank_key(rep(False, 3, 99), 0.1),
    }
    order = sorted(keys, key=keys.get)
    assert order == ["valid_high_less_corridor", "valid_high", "valid_low", "invalid_one", "invalid_three"]


@pytest.mark.slow
def test_app_best_of_n_shows_a_ranked_table_and_keeps_the_best():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=300).run()
    at.checkbox[0].check().run()
    for n in at.number_input:
        if n.label.startswith("Bedrooms"):
            n.set_value(2)
    for sl in at.slider:
        if sl.label.startswith("Candidates"):
            sl.set_value(3)
    at.run()
    next(b for b in at.button if "Generate" in b.label).click()
    at.run()
    assert not at.exception and not at.error
    rows = at.table[0].value.to_dict("records")   # st.table: the themed HTML table
    assert len(rows) == 3 and [r["best"] for r in rows].count("yes") == 1
    assert rows[0]["best"] == "yes" and rows[0]["quality /100"] == max(r["quality /100"] for r in rows)
