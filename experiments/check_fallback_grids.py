# Usage (from the project root): python3 experiments/check_fallback_grids.py results/prebuild_2026-10-21.log 14
# Rebuilds each request that ended on a fallback grid from the prebuild log, generates a sample with seed 1 and validates it.
import sys, re, ast, time, json, logging
sys.path.insert(0, "src")
logging.disable(logging.CRITICAL)
from tileset import Tileset
from multi_floor import generate_multi_floor_building
from floorplan import FloorPlan
from constraints import validate_building
log = open(sys.argv[1]).read().splitlines()
fallback, flag = [], None
for line in log:
    if line.startswith("no grid met") or line.startswith("no grid gave clean"):
        flag = "target" if line.startswith("no grid met") else "clean"
    m = re.match(r"\[(\d+)/517\]\s+\d+s\s+\((\d+), (\d+)\)\s+(\[.*\])", line)
    if m:
        if flag:
            floors = ast.literal_eval(m.group(4))
            req = {"LIV": 1}
            for f in floors:
                for k in ("BED", "BATH", "KIT", "BALC"):
                    if f.get(k): req[k] = req.get(k, 0) + f[k]
            fallback.append((len(floors), req, flag, (int(m.group(2)), int(m.group(3)))))
        flag = None
print("fallback requests:", len(fallback), "of 517 logged", flush=True)
fallback.sort(key=lambda x: (x[1].get("BED", 0) + x[1].get("BATH", 0)))
n = int(sys.argv[2]); step = max(1, len(fallback) // n)
sample = fallback[::step][:n]
ts = Tileset.load("data/tileset_core.json")
bad = 0
for floors, req, why, grid in sample:
    t = time.time()
    try:
        fl = generate_multi_floor_building(ts, num_floors=floors, room_counts=req, seed=1)
        rep = validate_building([FloorPlan.from_grid(f.grid, ts, f.floor_number) for f in fl], req)
        hard = sum(len(f.hard_violations) for f in rep.floors) + len([v for v in rep.building_violations if v.severity.value == "hard"])
        status = f"valid={rep.valid} hard={hard} quality={rep.mean_quality:.0f}" if hasattr(rep, "mean_quality") else f"valid={rep.valid} hard={hard}"
    except Exception as e:
        status = f"ERROR {type(e).__name__}: {e}"; hard = 99
    bad += (hard != 0)
    print(f"{floors}f {req} grid{grid} [{why}] -> {status} ({time.time()-t:.1f}s)", flush=True)
print("sample size", len(sample), "with problems", bad)
