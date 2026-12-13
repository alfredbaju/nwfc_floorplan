"""Contradictions are recorded: where they happened, why, how many backtracks
it took, and whether the solver recovered. The cases below are real ones
found on random 5% subsets of the tileset and on the curated 16-tile set that
is not subcomplete; seeds are pinned."""
import random

import pytest

from nwfc import NWFCError, solve_nwfc
from tileset import Tileset
from wfc_core import Contradiction, WFCGrid, solve

BASE = Tileset.load("data/tileset_core.json")


def subset(fraction, seed):
    rng = random.Random(seed)
    ids = sorted(BASE.tiles)
    keep = set(rng.sample(ids, max(1, int(len(ids) * fraction))))
    return Tileset(BASE.edge_types, BASE.room_types, BASE.adjacency_compatibility, {i: BASE.tiles[i] for i in keep})


def test_contradiction_carries_cell_and_cause():
    exc = Contradiction("x", cell=(2, 3), cause="propagation")
    assert exc.cell == (2, 3) and exc.cause == "propagation"
    assert Contradiction("plain").cell is None  # old-style raises still work


def test_wfc_restart_is_recorded_with_its_cell():
    random.seed(4)
    events = []
    _, restarts = solve(WFCGrid(rows=19, cols=19, tileset=subset(0.05, 4)), max_restarts=50, events=events)
    assert restarts == 1 and len(events) == restarts
    assert events[0]["kind"] == "restart" and events[0]["cause"] == "propagation"
    r, c = events[0]["cell"]
    assert 0 <= r < 19 and 0 <= c < 19


def test_wfc_events_are_optional():
    random.seed(1)
    _, restarts = solve(WFCGrid(rows=7, cols=7, tileset=BASE))
    assert restarts == 0


def test_nwfc_recovers_and_reports_where_it_struggled():
    # Pinned case. Re-pinned from seed 28 when N-WFC's tile ordering became a
    # lazy draw (different random stream, so seed 28 no longer backtracks).
    random.seed(61)
    result = solve_nwfc(subset(0.05, 61), A=6, B=6, C=4, max_time_seconds=30)
    report = result.contradiction_report()
    assert result.exterior_backtracks == 4 and len(result.events) == 4
    assert report["recovered"] and report["exterior_backtracks"] == 4
    assert report["hotspots"][0] == {"subgrid": (4, 0), "failures": 2}
    for ev in result.events:
        assert ev["kind"] == "exterior_backtrack" and ev["discarded"] >= 1 and ev["error"]


def test_nwfc_failure_carries_the_history():
    random.seed(0)
    with pytest.raises(NWFCError) as caught:
        solve_nwfc(subset(0.05, 0), A=6, B=6, C=4, max_time_seconds=30)
    err = caught.value
    assert isinstance(err, RuntimeError)  # callers that retry on RuntimeError are unaffected
    assert err.at == (5, 5) and err.exterior_backtracks == 200 and len(err.events) == 200


def test_curated_tileset_fails_before_any_collapse():
    """The curated 16 tiles are not subcomplete: a subgrid inherits edges from
    its neighbours that no tile can satisfy, so it is contradictory before it
    has made a single choice (the failure the base paper's subcompleteness
    condition exists to rule out)."""
    reduced = Tileset.load("data/tileset_reduced_nonsubcomplete.json")
    random.seed(1)
    with pytest.raises(NWFCError) as caught:
        solve_nwfc(reduced, A=6, B=6, C=4, max_time_seconds=30)
    assert any("before any collapse" in ev["error"] for ev in caught.value.events)
