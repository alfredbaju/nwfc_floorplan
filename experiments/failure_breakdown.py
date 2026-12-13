"""Which hard rule broke, for every first-attempt failure of the whole-space sweep (phase2/results/failure_breakdown.csv).

    python experiments/failure_breakdown.py

Re-runs each (request, seed) of results full_space_first_attempt.csv whose building broke a hard rule (the same seed gives the same
building) and records the names of the broken rules. Run it on an otherwise idle machine; it takes a few minutes.
"""
import csv
import multiprocessing as mp
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), HERE]
os.chdir(ROOT)
OUT = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
_TS = _SC = None


def _init():
    global _TS, _SC
    from heuristic_model import ContextScorer
    from tileset import Tileset
    _TS = Tileset.load(os.path.join(ROOT, "data", "tileset_core.json"))
    _SC = ContextScorer.load(os.path.join(ROOT, "data", "context_scorer.npz"))
    # the sweep ran before its failures were put on the refusal list: switch the list off to rebuild those buildings
    import multi_floor
    multi_floor._UNSUPPORTED, multi_floor._UNSUPPORTED_LIV = set(), set()


def _one(row):
    from timed_generation import Job, run_job
    floors, bed, bath, kit, balc, seed = (int(row[k]) for k in ("floors", "bed", "bath", "kit", "balc", "seed"))
    counts = {"BED": bed, "BATH": bath, "KIT": kit, "LIV": 1}
    if balc:
        counts["BALC"] = balc
    try:
        o = run_job(_TS, _SC, Job(floors, counts), seed)
        names = sorted({n for n, _ in o.rules["hard"]})
        return [floors, bed, bath, kit, balc, seed, o.hard, ";".join(names)]
    except Exception as exc:   # noqa: BLE001
        return [floors, bed, bath, kit, balc, seed, -1, f"error: {type(exc).__name__}"]


if __name__ == "__main__":
    with open(os.path.join(OUT, "full_space_first_attempt.csv"), newline="") as fh:
        bad = [r for r in csv.DictReader(fh) if int(r["hard"]) != 0]
    print(f"{len(bad)} first-attempt failures to explain", flush=True)
    with mp.get_context("spawn").Pool(8, initializer=_init) as pool:
        rows = pool.map(_one, bad, chunksize=1)
    with open(os.path.join(OUT, "failure_breakdown.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["floors", "bed", "bath", "kit", "balc", "seed", "hard", "broken_rules"])
        w.writerows(rows)
    c = Counter(n for r in rows for n in str(r[7]).split(";") if n)
    print("buildings that broke each rule (a building can break several):")
    for name, n in c.most_common():
        print(f"  {name:28s} {n:4d}  ({100 * n / len(rows):.0f}% of {len(rows)} failures)")
