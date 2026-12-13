# Usage (from the project root): python experiments/scorer_ablation.py [seeds]
# Learned-scorer ablation: the same requests and seeds with the ResPlan scorer on and off, every building judged by
# constraints.validate_building. Writes phase2/results/exp_scorer_ablation.csv and prints a table.
import csv
import os
import statistics as st
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)

from constraints import validate_building  # noqa: E402
from floorplan import FloorPlan  # noqa: E402
from heuristic_model import ContextScorer  # noqa: E402
from multi_floor import generate_multi_floor_building  # noqa: E402
from tileset import Tileset  # noqa: E402

REQUESTS = {
    "small 1f": (1, {"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}),
    "medium 1f": (1, {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}),
    "medium 2f": (2, {"BED": 4, "BATH": 3, "KIT": 1, "LIV": 1, "BALC": 1}),
    "large 2f": (2, {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}),
}
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20

ts = Tileset.load("data/tileset_core.json")
scorer = ContextScorer.load("data/context_scorer.npz")
rows = []
for name, (floors, counts) in REQUESTS.items():
    for seed in range(1, N + 1):
        grids = {}
        for mode, sc in (("off", None), ("on", scorer)):
            t = time.perf_counter()
            fl = generate_multi_floor_building(ts, num_floors=floors, room_counts=counts, seed=seed, context_scorer=sc)
            dt = time.perf_counter() - t
            plans = [FloorPlan.from_grid(f.grid, ts, f.floor_number) for f in fl]
            rep = validate_building(plans, counts)
            hard = sum(len(f.hard_violations) for f in rep.floors) + len(
                [v for v in rep.building_violations if v.severity.value == "hard"])
            grids[mode] = [f.grid for f in fl]
            rows.append(dict(request=name, seed=seed, scorer=mode, hard=hard, quality=rep.quality_score,
                             time_s=round(dt, 2), same_as_off=int(mode == "off" or grids["on"] == grids["off"])))
        print(name, seed, flush=True)

_OUT = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
os.makedirs(_OUT, exist_ok=True)
with open(os.path.join(_OUT, "exp_scorer_ablation.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("\nrequest | scorer | n | all hard rules passed | mean quality | mean time s | layouts identical to off")
for name in REQUESTS:
    for mode in ("off", "on"):
        r = [x for x in rows if x["request"] == name and x["scorer"] == mode]
        print(f"{name} | {mode} | {len(r)} | {sum(x['hard'] == 0 for x in r)}/{len(r)} | "
              f"{st.mean(x['quality'] for x in r):.1f} | {st.mean(x['time_s'] for x in r):.1f} | "
              f"{sum(x['same_as_off'] for x in r) if mode == 'on' else '-'}")
