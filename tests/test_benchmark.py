"""Tests for the benchmark library: the statistics must be right, and each
trial type must produce the fields the experiments rely on."""
import math

import pytest

import benchmark as bm
from tileset import Tileset


@pytest.fixture(scope="module")
def tileset():
    return Tileset.load("data/tileset_core.json")


def test_summarize():
    s = bm.summarize([1, 2, 3, 4, 100])
    assert s["n"] == 5 and s["median"] == 3 and s["max"] == 100
    assert s["mean"] == pytest.approx(22.0)
    assert math.isnan(bm.summarize([])["mean"])


def test_wilson_interval_behaves_at_the_extremes():
    lo, hi = bm.wilson_interval(0, 10)
    assert lo == 0.0 and 0.2 < hi < 0.4
    lo, hi = bm.wilson_interval(10, 10)
    assert hi == 1.0 and 0.6 < lo < 0.8
    lo, hi = bm.wilson_interval(50, 100)
    assert lo < 0.5 < hi and hi - lo < 0.21
    assert math.isnan(bm.wilson_interval(0, 0)[0])


def test_diversity():
    a = [["x", "x"], ["x", "x"]]
    b = [["x", "y"], ["x", "x"]]
    same = bm.diversity([a, a, a])
    assert same["unique_share"] == pytest.approx(1 / 3) and same["mean_distance"] == 0.0
    d = bm.diversity([a, b])
    assert d["unique_share"] == 1.0 and d["mean_distance"] == pytest.approx(0.25)
    # a layout and its mirror image are distinct layouts but one shape
    left, right = [["x", "y"], ["x", "x"]], [["y", "x"], ["x", "x"]]
    m = bm.diversity([left, right])
    assert m["unique_share"] == 1.0 and m["unique_share_up_to_mirror"] == 0.5


def test_run_parallel_matches_sequential_and_keeps_order():
    jobs = [(i,) for i in range(8)]
    square = lambda x: x * x  # noqa: E731  (fork workers need no pickling of the function)
    assert bm.run_parallel(square, jobs, workers=1) == [i * i for i in range(8)]
    assert bm.run_parallel(square, jobs, workers=4) == [i * i for i in range(8)]


def test_aggregate_and_private_fields():
    trials = [{"success": 1, "time_s": 1.0, "_grid": [["a"]]}, {"success": 1, "time_s": 3.0, "_grid": [["b"]]},
              {"success": 0, "time_s": 9.0}]
    row = bm.aggregate(trials, ["time_s"])
    assert row["success_rate"] == pytest.approx(2 / 3)
    assert row["time_s_mean"] == pytest.approx(2.0)  # failures excluded from the mean
    assert row["diversity_mean_distance"] == 1.0
    assert all(not k.startswith("_") for t in bm.strip_private(trials) for k in t)


def test_wfc_trial(tileset):
    t = bm.wfc_trial(tileset, 7, 7, seed=1)
    assert t["success"] == 1 and t["structural_valid"] == 1 and t["time_s"] > 0
    assert t["contradictions"] >= 0 and len(t["_grid"]) == 7
    again = bm.wfc_trial(tileset, 7, 7, seed=1)
    assert again["_grid"] == t["_grid"]  # seeded


def test_nwfc_trial_and_memory(tileset):
    t = bm.nwfc_trial(tileset, 2, 2, 4, seed=1, measure_memory=True)
    assert t["success"] == 1 and t["rows"] == 7 and t["peak_kb"] > 0
    assert {"subgrid_restarts", "exterior_backtracks", "reachable"} <= set(t)


def test_zoned_trial_reports_rule_checks(tileset):
    t = bm.zoned_trial(tileset, {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}, 1, seed=1)
    assert t["success"] == 1 and t["valid"] == 1 and t["counts_ok"] == 1
    assert 0 < t["corridor_max"] < 0.5 and 0 <= t["quality"] <= 100


def test_environment_info():
    info = bm.environment_info()
    assert info["python"] and info["cpu_count"]
