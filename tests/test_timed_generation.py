"""Generation within a hard time limit, with layouts that are never repeated."""

import json
import os
import sys
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import diversity
from timed_generation import (HARD_LIMIT_SECONDS, Job, LayoutStore, WorkerPool, diversity_distance,
                              draw_random_request, generate)

SMALL = Job(1, {"BED": 3, "BATH": 3, "KIT": 1, "LIV": 1})
TWO = Job(2, {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2})
HEAVY = Job(3, {"BED": 8, "BATH": 8, "KIT": 1, "LIV": 1, "BALC": 3})


@pytest.fixture(scope="module")
def pool():
    p = WorkerPool(size=4)
    yield p
    p.close()


def _arr(seed, shape=(1, 6, 6)):
    return np.random.RandomState(seed).randint(1, 8, size=shape).astype(np.uint8)


# ---- the record of layouts already shown ------------------------------------------------------------------------

def test_store_distance_is_zero_for_the_same_layout_and_for_its_mirror_images():
    store = LayoutStore(None)
    a = _arr(1)
    store.add("k", 1, a)
    assert store.distance("k", a) == 0.0
    assert store.distance("k", a[:, ::-1, :]) == 0.0
    assert store.distance("k", a[:, :, ::-1]) == 0.0
    assert store.distance("k", a[:, ::-1, ::-1]) == 0.0
    assert store.distance("k", _arr(2)) > 0.5
    assert store.distance("other key", a) == 1.0                # nothing recorded for another request
    assert store.distance("k", _arr(3, (1, 5, 5))) == 1.0       # a different grid size is a different layout


def test_store_agrees_with_diversity_layout_distance():
    a, b = _arr(5), _arr(6)
    store = LayoutStore(None)
    store.add("k", 0, a)
    sig = lambda x: tuple(tuple(tuple(str(v) for v in row) for row in floor) for floor in x)
    assert store.distance("k", b) == pytest.approx(diversity.layout_distance(sig(a), sig(b)))


def test_store_extra_layouts_count_too():
    store = LayoutStore(None)
    a = _arr(1)
    assert store.distance("k", a, [a]) == 0.0
    assert diversity_distance(a, [a]) == 0.0 and diversity_distance(a, []) == 1.0


def test_store_persists_across_instances_and_skips_damaged_lines(tmp_path):
    path = str(tmp_path / "h.jsonl")
    s1 = LayoutStore(path)
    s1.add("k", 11, _arr(1))
    s1.add("k", 12, _arr(2))
    with open(path, "a") as fh:
        fh.write("this is not json\n" + json.dumps({"k": "k", "seed": 1, "shape": [1, 6, 6], "z": "!!"}) + "\n")
    s2 = LayoutStore(path)
    assert s2.count("k") == 2 and s2.seeds("k") == {11, 12}
    assert s2.distance("k", _arr(1)) == 0.0


def test_store_is_bounded():
    store = LayoutStore(None, limit=3)
    for i in range(6):
        store.add("k", i, _arr(i))
    assert store.count("k") == 3 and store.seeds("k") == {3, 4, 5}


def test_job_key_ignores_zero_counts_and_separates_requests():
    assert Job(2, {"BED": 2, "BATH": 1, "BALC": 0}).key() == Job(2, {"BATH": 1, "BED": 2}).key()
    assert Job(2, {"BED": 2}).key() != Job(1, {"BED": 2}).key()
    assert Job(1, {"BED": 2}, second_entrance=True).key() != Job(1, {"BED": 2}).key()


def test_random_requests_are_supported():
    import random
    from suggest import refusal_reason
    rng = random.Random(3)
    for _ in range(40):
        floors, counts = draw_random_request(rng)
        assert refusal_reason(floors, counts) is None


# ---- generating -----------------------------------------------------------------------------------------------

def test_a_fixed_seed_reproduces_the_same_layout(pool):
    a = generate(pool, SMALL, fixed_seed=12345)
    b = generate(pool, SMALL, fixed_seed=12345)
    assert a.outcomes[0].seed == b.outcomes[0].seed == 12345
    assert np.array_equal(a.outcomes[0].signature, b.outcomes[0].signature)


def test_fixed_seeds_for_several_candidates_are_consecutive(pool):
    batch = generate(pool, SMALL, want=3, fixed_seed=100)
    assert sorted(o.seed for o in batch.outcomes) == [100, 101, 102]


def test_random_generations_are_never_repeated(pool):
    """Six random generations of a small request: none is identical to (or a mirror image of) an earlier one."""
    store = LayoutStore(None)
    shown = []
    for _ in range(6):
        batch = generate(pool, SMALL, store=store)
        assert batch.outcomes and not batch.timed_out
        shown.append(batch.outcomes[0].signature)
    for i, a in enumerate(shown):
        for b in shown[i + 1:]:
            assert diversity_distance(a, [b]) > 0.0
    assert store.count(SMALL.key()) == 6


def test_a_new_layout_is_preferred_to_a_barely_different_one(pool):
    store = LayoutStore(None)
    seen = []
    for _ in range(3):
        out = generate(pool, SMALL, store=store).outcomes[0]
        seen.append(out)
    assert seen[0].novelty == 1.0                                   # nothing to compare the first with
    assert all(o.novelty > 0.0 for o in seen)
    assert max(o.novelty for o in seen[1:]) >= diversity.DEFAULT_MIN_DISTANCE   # a visibly different one was found


def test_candidates_of_one_run_differ_from_each_other_and_from_earlier_runs(pool):
    store = LayoutStore(None)
    first = generate(pool, SMALL, store=store).outcomes[0]
    batch = generate(pool, SMALL, want=3, store=store)
    layouts = [first.signature] + [o.signature for o in batch.outcomes]
    assert len(batch.outcomes) == 3
    for i, a in enumerate(layouts):
        for b in layouts[i + 1:]:
            assert diversity_distance(a, [b]) > 0.0


def test_random_results_pass_every_hard_rule_when_one_can_be_found(pool):
    batch = generate(pool, TWO, want=2)
    assert len(batch.outcomes) == 2 and all(o.hard == 0 for o in batch.outcomes) and not batch.degraded


def test_a_nearly_exhausted_request_never_returns_a_repeat(pool):
    """Record 80 layouts of a small request (most of what it admits), then ask for more: whatever comes back is
    not identical to any recorded layout, and if nothing new is left, nothing comes back."""
    store = LayoutStore(None)
    for o in generate(pool, SMALL, want=80, fixed_seed=5000, budget=50.0).outcomes:
        store.add(SMALL.key(), o.seed, o.signature)
    recorded = store.arrays(SMALL.key())
    assert len(recorded) >= 60
    for _ in range(2):
        batch = generate(pool, SMALL, store=store, budget=30.0)
        for o in batch.outcomes:
            assert diversity_distance(o.signature, recorded) > 0.0
            assert o.novelty > 0.0
        if not batch.outcomes:
            assert batch.exhausted or batch.timed_out


def test_the_deadline_is_kept_and_the_pool_recovers(pool):
    t0 = time.monotonic()
    batch = generate(pool, HEAVY, budget=1.5, started=t0)
    took = time.monotonic() - t0
    assert batch.timed_out and batch.outcomes == []
    assert took < 4.0, took                                      # busy workers were killed at the deadline
    again = generate(pool, SMALL)                                 # replacements are alive and warm
    assert again.outcomes and again.outcomes[0].hard == 0


def test_time_waiting_for_a_worker_counts_against_the_deadline(pool):
    started = time.monotonic() - 100.0                            # the click was long ago
    batch = generate(pool, SMALL, budget=5.0, started=started)
    assert batch.timed_out and batch.outcomes == []


def test_the_hard_limit_is_one_minute():
    assert HARD_LIMIT_SECONDS == 60.0
