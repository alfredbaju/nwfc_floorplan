"""Generation traces and the GIF renderer."""
import random

from tileset import Tileset
from generation_trace import render_gif, trace_nwfc, trace_wfc

BASE = Tileset.load("data/tileset_core.json")


def test_wfc_trace_ends_complete_and_gets_more_decided():
    frames = trace_wfc(BASE, 7, 7, seed=1)
    assert frames[-1].kind == "final"
    assert all(t is not None for row in frames[-1].room_types for t in row)
    decided = [sum(t is not None for row in f.room_types for t in row) for f in frames]
    assert decided == sorted(decided) and decided[0] < decided[-1] == 49


def test_wfc_trace_shows_a_contradiction_and_the_restart():
    rng = random.Random(4)
    ids = sorted(BASE.tiles)
    keep = set(rng.sample(ids, int(len(ids) * 0.05)))
    small = Tileset(BASE.edge_types, BASE.room_types, BASE.adjacency_compatibility, {i: BASE.tiles[i] for i in keep})
    frames = trace_wfc(small, 19, 19, seed=4)
    bad = [f for f in frames if f.kind == "contradiction"]
    assert len(bad) == 1 and bad[0].focus and "restart" in bad[0].label
    assert frames[-1].kind == "final" and "1 restart" in frames[-1].label


def test_nwfc_trace_has_one_frame_per_subgrid():
    frames = trace_nwfc(BASE, 2, 2, 4, seed=1)
    solved = [f for f in frames if f.kind == "step"]
    assert len(solved) == 4 and frames[-1].kind == "final"
    assert all(t is not None for row in frames[-1].room_types for t in row)


def test_nwfc_trace_records_failure_on_a_non_subcomplete_tileset():
    reduced = Tileset.load("data/tileset_reduced_nonsubcomplete.json")
    frames = trace_nwfc(reduced, 4, 4, 4, seed=1, max_exterior_backtracks=20)
    assert any(f.kind == "backtrack" for f in frames)
    assert frames[-1].kind == "contradiction" and "FAILED" in frames[-1].label


def test_render_gif_writes_a_gif(tmp_path):
    out = tmp_path / "t.gif"
    render_gif(trace_nwfc(BASE, 2, 2, 4, seed=1), str(out), fps=4, hold_last=2)
    assert out.read_bytes()[:6] in (b"GIF87a", b"GIF89a") and out.stat().st_size > 1000
