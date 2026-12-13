"""Room shares of the large two-floor request over many seeds (the numbers in the report's "Room Shares" section).

    python experiments/room_shares.py [seeds]     # default 60; writes phase2/results/room_shares.csv and prints a summary

Share = cells of the room type(s) / cells of the floor, on the finished tile grid, as the validator measures them.
"""
import csv
import multiprocessing as mp
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)

COUNTS = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}
FLOORS = 2


def one(seed):
    from floorplan import FloorPlan
    from heuristic_model import ContextScorer
    from multi_floor import generate_multi_floor_building
    from tileset import Tileset
    ts = Tileset.load(os.path.join(ROOT, "data", "tileset_core.json"))
    sc = ContextScorer.load(os.path.join(ROOT, "data", "context_scorer.npz"))
    floors = generate_multi_floor_building(ts, num_floors=FLOORS, room_counts=dict(COUNTS), seed=seed, context_scorer=sc)
    rows = []
    for f in floors:
        p = FloorPlan.from_grid(f.grid, ts, f.floor_number)
        rows.append([seed, f.floor_number, round(p.share_of("COR", "ENT"), 4), round(p.share_of("KIT"), 4),
                     round(p.share_of("BED"), 4), round(p.share_of("LIV"), 4), round(p.share_of("BATH"), 4), round(p.share_of("BALC"), 4), round(p.share_of("STAIR"), 4)])
    return rows


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    with mp.get_context("spawn").Pool(8) as pool:
        rows = [r for part in pool.map(one, range(1, n + 1)) for r in part]
    out = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "room_shares.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "floor", "corridor", "kitchen", "bedrooms", "living", "bathrooms", "balconies", "staircase"])
        w.writerows(rows)
    print(f"{n} seeds, request {FLOORS} floors {COUNTS}")
    for fl in (1, 2):
        rs = [r for r in rows if r[1] == fl]
        for i, name in enumerate(["corridor", "kitchen", "bedrooms", "living", "bathrooms", "balconies", "staircase"], start=2):
            v = [r[i] * 100 for r in rs]
            print(f"floor {fl} {name:10s} min {min(v):5.1f}%  mean {st.mean(v):5.1f}%  max {max(v):5.1f}%")
