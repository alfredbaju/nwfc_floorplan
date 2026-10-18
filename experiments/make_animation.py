"""Render the example GIFs in docs/media: how WFC and N-WFC build a layout.

    python experiments/make_animation.py
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)

from generation_trace import render_gif, trace_nwfc, trace_wfc  # noqa: E402
from tileset import Tileset  # noqa: E402

OUT = os.path.join(ROOT, "docs", "media")
os.makedirs(OUT, exist_ok=True)
base = Tileset.load("data/tileset_core.json")

print("baseline WFC, 13x13")
render_gif(trace_wfc(base, 13, 13, seed=3, max_frames=90), os.path.join(OUT, "wfc_13x13.gif"), fps=8)

print("N-WFC, 4x4 subgrids (13x13)")
render_gif(trace_nwfc(base, 4, 4, 4, seed=3), os.path.join(OUT, "nwfc_4x4.gif"), fps=3)

# a real recovery: a 5% subset of the tiles makes N-WFC hit conflicts and redo subgrids
rng = random.Random(28)
ids = sorted(base.tiles)
keep = set(rng.sample(ids, int(len(ids) * 0.05)))
small = Tileset(base.edge_types, base.room_types, base.adjacency_compatibility, {i: base.tiles[i] for i in keep})
print("N-WFC with contradictions (5% of the tiles)")
render_gif(trace_nwfc(small, 6, 6, 4, seed=28), os.path.join(OUT, "nwfc_with_backtracking.gif"), fps=3)
print("saved to", OUT)
