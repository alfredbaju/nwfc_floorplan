# Usage (from the project root): python experiments/reproducibility_table.py
# Reproducibility seed table: every building figure in the report appendix and the paper, regenerated from its
# (request, seed) with the library path, and checked with the independent validator. Writes
# phase2/results/reproducibility_table.csv and phase2/docs/REPRODUCIBILITY.md.
#
# The requests are the ones printed in the figure captions (report/Appendix.tex, paper/paper.tex); nothing is
# guessed. The learned scorer is used, as it is in the app by default.

import csv
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import matplotlib
matplotlib.use("Agg")

from constraints import validate_building
from floorplan import FloorPlan
from heuristic_model import ContextScorer
from multi_floor import generate_multi_floor_building
from tileset import Tileset

ROOT = os.path.join(os.path.dirname(__file__), "..")
TWO = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}
# (seed, floors, request, figure files, where it appears)
FIGURES = [
    (11, 1, {"BED": 3, "BATH": 3, "KIT": 1, "LIV": 1}, "p11-1.png", "report appendix, paper Fig. 'more'"),
    (498637, 2, TWO, "p498637-1.png, p498637-2.png", "report appendix, paper Fig. 'plans'"),
    (28010, 2, TWO, "p28010-1.png, p28010-2.png", "report appendix, paper Fig. 'more' (ground floor)"),
    (186819, 2, TWO, "p186819-1.png, p186819-2.png", "report appendix"),
    (199653, 2, TWO, "p199653-1.png, p199653-2.png", "report appendix"),
    (555454, 2, TWO, "p555454-1.png, p555454-2.png", "report appendix"),
    (601049, 2, TWO, "p601049-1.png, p601049-2.png", "report appendix"),
    (906820, 2, TWO, "p906820-1.png, p906820-2.png", "report appendix"),
    (947345, 3, {"BED": 6, "BATH": 6, "KIT": 1, "LIV": 1, "BALC": 2}, "p947345-1..3.png", "report appendix, paper"),
    (821522, 3, {"BED": 7, "BATH": 7, "KIT": 1, "LIV": 1, "BALC": 3}, "p821522-1..3.png", "report appendix"),
]
# Experiment figures: (figure, script, seed rule). Trial counts are the N_TRIALS constants in each script.
EXPERIMENTS = [
    ("E1 time vs size", "experiments/e1_time_vs_size.py", "random.seed(1000 + trial), trial 0..4 (N_TRIALS = 5)"),
    ("E2 backtracking rate", "experiments/e2_backtracking_rate.py", "random.seed(2000 + trial), trial 0..14 (N_TRIALS = 15)"),
    ("E3 solvability", "experiments/e3_solvability.py", "random.seed(3000 + trial), trial 0..19 (N_TRIALS = 20)"),
    ("E4 case studies", "experiments/e4_case_studies.py", "seeds 4000, 4001, ... until 5 successful cases (N_CASES = 5); a failed seed is skipped"),
    ("E5 ablation", "experiments/e5_ablation.py", "random.seed(4000 + trial), trial 0..19 (N_TRIALS = 20)"),
    ("Scorer on/off table", "experiments/scorer_ablation.py", "seeds 1..N for each request (N is the script's argument)"),
    ("Experiments A-E (benchmarks)", "experiments/benchmarks.py", "seeds range(trials) per configuration; see the script's trial arguments"),
]


def counts_text(req):
    return ", ".join(f"{req.get(k, 0)} {n}" for k, n in (("BED", "bed"), ("BATH", "bath"), ("KIT", "kit"), ("BALC", "balc")))


def main():
    ts = Tileset.load(os.path.join(ROOT, "data", "tileset_core.json"))
    scorer = ContextScorer.load(os.path.join(ROOT, "data", "context_scorer.npz"))
    rows = []
    for seed, floors, req, files, where in FIGURES:
        t0 = time.perf_counter()
        building = generate_multi_floor_building(ts, num_floors=floors, room_counts=dict(req), C=4,
                                                 enforce_layer2=True, context_scorer=scorer, seed=seed)
        secs = time.perf_counter() - t0
        plans = [FloorPlan.from_grid(f.grid, ts, f.floor_number) for f in building]
        report = validate_building(plans, req)
        hard = sum(len(f.hard_violations) for f in report.floors) + len(report.building_violations)
        actual = {}
        for f in building:
            for k, v in f.room_counts_actual.items():
                actual[k] = actual.get(k, 0) + v
        counts_ok = all(actual.get(k, 0) == req.get(k, 0) for k in ("BED", "BATH", "KIT", "BALC"))
        grid = " + ".join(f"{len(f.grid)}x{len(f.grid[0])}" for f in building) if floors > 1 else f"{len(building[0].grid)}x{len(building[0].grid[0])}"
        rows.append({
            "seed": seed, "floors": floors, "request": counts_text(req), "grid_tiles": grid,
            "all_hard_rules_pass": report.valid, "hard_rules_broken": hard,
            "quality": round(report.quality_score, 1),
            "all_floors_reachable": all(f.reachable for f in building), "room_counts_as_requested": counts_ok,
            "seconds": round(secs, 1), "figure_files": files, "appears_in": where,
        })
        print(rows[-1])
    csv_path = os.path.join(os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results"), "reproducibility_table.csv")
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    today = time.strftime("%d %b %Y")
    md = ["# Reproducibility seed table", "",
          f"Generated by `experiments/reproducibility_table.py` on {today}. Regenerate with "
          "`../venv315/bin/python experiments/reproducibility_table.py` (about a minute; grids come from the prebuilt cache).", "",
          "## Building figures (report appendix and paper)", "",
          "Each row regenerates the building from its request and seed (`generate_multi_floor_building`, Layer 2 on, learned "
          "scorer on) and checks it with the independent validator. The requests are the ones in the figure captions. "
          "The same request and seed give the same building on every run of the same code, and the share code "
          "(`src/sharecode.py`) is built on that. The figure files were drawn by earlier versions of the app, so a "
          "regenerated building can differ from a figure, for example by a left-right mirror image: for seed 498637 the "
          "regenerated ground floor has the same room arrangement as the figure, mirrored. The figures are therefore "
          "examples of the generator's output, and this table is the check that each (request, seed) still gives a valid building today. "
          "Seed 11 (one floor) was drawn with the app's one-floor route; the table uses the library route for every row.", "",
          "| Seed | Floors | Request | Grid (tiles) | Hard rules pass | Broken | Quality /100 | Reachable | Counts as requested | Time (s) | Figure files | Appears in |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['seed']} | {r['floors']} | {r['request']} | {r['grid_tiles']} | {'yes' if r['all_hard_rules_pass'] else 'NO'} | "
                  f"{r['hard_rules_broken']} | {r['quality']} | {'yes' if r['all_floors_reachable'] else 'NO'} | "
                  f"{'yes' if r['room_counts_as_requested'] else 'NO'} | {r['seconds']} | {r['figure_files']} | {r['appears_in']} |")
    md += ["", "Times are one run on the development machine with a cached grid; they vary with load.", "",
           "## Experiment figures and tables", "",
           "These are produced by scripts with fixed seed rules, so re-running a script reproduces its data "
           "(timings aside). Output files are in `data/generated/` and `phase2/results/`.", "",
           "| Figure or table | Script | Seeds |", "|---|---|---|"]
    md += [f"| {a} | `{b}` | {c} |" for a, b, c in EXPERIMENTS]
    md += ["", "Experiments E1-E5 and the benchmarks have not been re-run since the generator changes of 8 Dec 2026; "
           "re-running them is a separate step (see `docs/HANDOFF.md`).", ""]
    with open(os.path.join(ROOT, "phase2", "docs", "REPRODUCIBILITY.md"), "w") as fh:
        fh.write("\n".join(md))


if __name__ == "__main__":
    main()
