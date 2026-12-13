"""Benchmark experiments A-E for the N-WFC floor-plan generator.

    python experiments/benchmarks.py a            # one experiment
    python experiments/benchmarks.py all --quick  # smoke run of everything
    python experiments/benchmarks.py versions     # shipped vs checkpoint vs HEAD
    python experiments/benchmarks.py b --scale 3  # three times the trials (tighter intervals)

A  Standard WFC vs N-WFC: time, success, contradictions, memory, validity,
   diversity over grid sizes, with and without Layer-2 room compatibility.
B  Scalability of the full pipeline (macro planner + N-WFC + repair) with
   building size and number of floors.
C  Constraint levels: tiles only, + room compatibility, + exact room counts
   (layout rules off), + all layout rules.
D  Tileset size: both generators on random subsets of the tileset and on the
   curated 16-tile set that lacks subcompleteness.
E  Seeds: reproducibility (same seed twice) and diversity across seeds.

Each writes phase2/results/<name>_trials.csv (one row per trial), phase2/results/<name>.csv
(one row per configuration) and, where useful, a PNG. phase2/results/environment.json
records the machine and commit. Timing experiments run single-process.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)

import benchmark as bm  # noqa: E402
from tileset import Tileset  # noqa: E402

RESULTS = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")   # Phase 2 data (results/ holds the frozen October Phase 1 data)
TILESET_PATH = os.path.join(ROOT, "data", "tileset_core.json")

# (rows=cols, A=B, C): A*(C-1)+1 == rows
SIZES = [(7, 2, 4), (10, 3, 4), (13, 4, 4), (16, 5, 4), (19, 6, 4), (25, 8, 4), (31, 10, 4), (37, 12, 4), (46, 15, 4)]

REQUESTS = {
    "small 1f": (1, {"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}),
    "medium 1f": (1, {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}),
    "large 1f": (1, {"BED": 4, "BATH": 4, "KIT": 1, "LIV": 1}),
    "medium 2f": (2, {"BED": 4, "BATH": 3, "KIT": 1, "LIV": 1, "BALC": 1}),
    "large 2f": (2, {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}),
    "dense 2f": (2, {"BED": 6, "BATH": 7, "KIT": 1, "LIV": 1, "BALC": 1}),
    "large 3f": (3, {"BED": 6, "BATH": 4, "KIT": 1, "LIV": 1, "BALC": 2}),
}


def warm_grid(ts, floors, counts, cold=False):
    """Do the one-off grid search for a request before fanning trials out to
    workers (otherwise every worker starts its own search, oversubscribing the
    machine and inflating the first trials' times). With cold=True the cached
    choice is dropped first, so the returned seconds are the true cold-start
    cost of a never-seen request."""
    import zoning
    from multi_floor import plan_shared_grid
    if cold:
        zoning._GRID_CHOICE_CACHE.clear()
        try:
            os.remove(zoning._GRID_CACHE_FILE)
        except OSError:
            pass
    t0 = time.perf_counter()
    plan_shared_grid(ts, floors, counts)
    return time.perf_counter() - t0


def save(name, trial_rows, summary_rows):
    bm.write_csv(os.path.join(RESULTS, f"{name}_trials.csv"), bm.strip_private(trial_rows))
    bm.write_csv(os.path.join(RESULTS, f"{name}.csv"), summary_rows)
    print(f"  saved results/{name}.csv ({len(summary_rows)} rows) and results/{name}_trials.csv")


def plot(name, draw):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    fig = plt.figure(figsize=(9, 5))
    draw(fig, plt)
    fig.tight_layout()
    fig.savefig(os.path.join(RESULTS, f"{name}.png"), dpi=130)
    plt.close(fig)


def n_trials(args, full):
    return max(3, full // 5) if args.quick else full * args.scale


# ---------------------------------------------------------------------- A


def exp_a(args):
    ts = Tileset.load(TILESET_PATH)
    trials_n = n_trials(args, 20)
    sizes = SIZES[:5] if args.quick else SIZES
    trial_rows, summary = [], []
    for layer2 in (False, True):
        for rows, A, C in sizes:
            for gen in ("wfc", "nwfc"):
                if gen == "wfc":
                    jobs = [(ts, rows, rows, seed, layer2, 50) for seed in range(trials_n)]
                    trials = bm.run_parallel(bm.wfc_trial, jobs, workers=1)
                    mem = bm.wfc_trial(ts, rows, rows, 0, layer2, 50, measure_memory=True).get("peak_kb")
                else:
                    jobs = [(ts, A, A, C, seed, layer2, 200, 60.0) for seed in range(trials_n)]
                    trials = bm.run_parallel(bm.nwfc_trial, jobs, workers=1)
                    mem = bm.nwfc_trial(ts, A, A, C, 0, layer2, 200, 60.0, measure_memory=True).get("peak_kb")
                row = {"layer2": int(layer2), "generator": gen, "grid": f"{rows}x{rows}", "cells": rows * rows}
                row.update(bm.aggregate(trials, ["time_s", "contradictions", "structural_valid", "reachable", "compat_rate"]))
                row["peak_kb"] = mem
                summary.append(row)
                trial_rows += trials
                print(f"  A layer2={int(layer2)} {gen:>4} {rows:>2}x{rows:<2} success {row['success_rate']:.2f} "
                      f"time {row['time_s_mean']:.3f}s contradictions {row['contradictions_mean']:.2f} "
                      f"mem {mem / 1024:.1f} MiB", flush=True)
    save("exp_a_wfc_vs_nwfc", trial_rows, summary)

    def draw(fig, plt):
        for i, layer2 in enumerate((0, 1)):
            ax = fig.add_subplot(1, 2, i + 1)
            for gen, colour in (("wfc", "#C0392B"), ("nwfc", "#1E2761")):
                rows_ = [r for r in summary if r["layer2"] == layer2 and r["generator"] == gen]
                ax.errorbar([r["cells"] for r in rows_], [r["time_s_mean"] for r in rows_],
                            yerr=[r["time_s_std"] for r in rows_], marker="o", label=gen.upper(), color=colour)
            ax.set_title("Layer-2 compatibility " + ("on" if layer2 else "off"))
            ax.set_xlabel("cells")
            ax.set_ylabel("time (s)")
            ax.grid(alpha=0.3)
            ax.legend()
    plot("exp_a_wfc_vs_nwfc", draw)


# ---------------------------------------------------------------------- B


def exp_b(args):
    ts = Tileset.load(TILESET_PATH)
    trials_n = n_trials(args, 10)
    names = ["small 1f", "medium 1f", "medium 2f"] if args.quick else list(REQUESTS)
    trial_rows, summary = [], []
    for name in names:
        floors, counts = REQUESTS[name]
        cold_s = warm_grid(ts, floors, counts, cold=True)
        jobs = [(ts, counts, floors, seed) for seed in range(trials_n)]
        trials = bm.run_parallel(bm.zoned_trial, jobs, workers=args.workers)
        for t in trials:
            t["request_name"] = name
        row = {"request": name, "floors": floors, "rooms": sum(v for k, v in counts.items() if k != "LIV") + floors,
               "grid_search_s": cold_s}
        row.update(bm.aggregate(trials, ["time_s", "valid", "hard_violations", "quality", "corridor_max",
                                         "corridor_mean", "counts_ok", "grid_rows", "grid_cols"]))
        summary.append(row)
        trial_rows += trials
        print(f"  B {name:>10}: success {row['success_rate']:.2f} valid {row['valid_mean']:.2f} "
              f"time {row['time_s_mean']:.1f}s (p95 {row['time_s_p95']:.1f}) corridor max {row['corridor_max_mean']:.2f}",
              flush=True)
    save("exp_b_pipeline_scalability", trial_rows, summary)

    def draw(fig, plt):
        ax = fig.add_subplot(1, 2, 1)
        ax.bar([r["request"] for r in summary], [r["time_s_mean"] for r in summary],
               yerr=[r["time_s_std"] for r in summary], color="#1E2761")
        ax.set_ylabel("time per building (s)")
        ax.tick_params(axis="x", rotation=40)
        ax.grid(axis="y", alpha=0.3)
        ax = fig.add_subplot(1, 2, 2)
        ax.bar([r["request"] for r in summary], [100 * r["valid_mean"] for r in summary], color="#2E7D32")
        ax.set_ylabel("buildings passing every hard rule (%)")
        ax.set_ylim(0, 105)
        ax.tick_params(axis="x", rotation=40)
        ax.grid(axis="y", alpha=0.3)
    plot("exp_b_pipeline_scalability", draw)


# ---------------------------------------------------------------------- C


def _level_trial(ts, level, counts, floors, seed):
    """One trial at a constraint level, validated against the full rule set."""
    import zoning
    from constraints import Requirements, validate_floorplan
    from floorplan import FloorPlan

    if level in ("L2 exact counts", "L3 all layout rules"):
        zoning.ENFORCE_LAYOUT_RULES = level == "L3 all layout rules"
        t = bm.zoned_trial(ts, counts, floors, seed)
        zoning.ENFORCE_LAYOUT_RULES = True
        t["level"] = level
        return t
    # tile-level levels: an N-WFC grid of about the size the pipeline would use
    A = 8
    layer2 = level == "L1 + room compatibility"
    t = bm.nwfc_trial(ts, A, A, 4, seed, enforce_layer2=layer2, max_time_seconds=60.0)
    t["level"] = level
    if t.get("success"):
        plan = FloorPlan.from_grid(t["_tiles"], ts, 1)
        report = validate_floorplan(plan, Requirements(room_counts=counts))
        hard = {v.constraint for v in report.hard_violations}
        t.update(valid=int(report.valid), hard_violations=len(report.hard_violations),
                 hard_names=";".join(sorted(hard)), counts_ok=int("room_counts" not in hard),
                 quality=report.quality_score, corridor_max=plan.share_of("COR", "ENT"))
    return t


def exp_c(args):
    ts = Tileset.load(TILESET_PATH)
    trials_n = n_trials(args, 20)
    levels = ["L0 tiles only", "L1 + room compatibility", "L2 exact counts", "L3 all layout rules"]
    requests = {"medium 1f": REQUESTS["medium 1f"]} if args.quick else {k: REQUESTS[k] for k in ("medium 1f", "medium 2f")}
    trial_rows, summary = [], []
    for rname, (floors, counts) in requests.items():
        for level in levels:
            if floors > 1 and level in ("L0 tiles only", "L1 + room compatibility"):
                continue  # tile-only levels have no notion of floors
            if level == "L3 all layout rules":
                warm_grid(ts, floors, counts)
            jobs = [(ts, level, counts, floors, seed) for seed in range(trials_n)]
            trials = bm.run_parallel(_level_trial, jobs, workers=1 if level.startswith(("L0", "L1")) else args.workers)
            for t in trials:
                t["request_name"] = rname
            row = {"request": rname, "level": level}
            row.update(bm.aggregate(trials, ["time_s", "valid", "counts_ok", "hard_violations", "quality", "corridor_max"]))
            summary.append(row)
            trial_rows += trials
            print(f"  C {rname:>10} {level:<24} success {row['success_rate']:.2f} fully valid {row.get('valid_mean', float('nan')):.2f} "
                  f"counts ok {row.get('counts_ok_mean', float('nan')):.2f} time {row['time_s_mean']:.2f}s", flush=True)
    save("exp_c_constraint_levels", trial_rows, summary)


# ---------------------------------------------------------------------- D


def _subset_tileset(base, fraction, seed):
    from tileset import Tileset as T
    rng = random.Random(seed)
    ids = sorted(base.tiles)
    keep = set(rng.sample(ids, max(1, int(len(ids) * fraction))))
    return T(base.edge_types, base.room_types, base.adjacency_compatibility, {i: base.tiles[i] for i in keep})


def exp_d(args):
    base = Tileset.load(TILESET_PATH)
    reduced = Tileset.load(os.path.join(ROOT, "data", "tileset_reduced_nonsubcomplete.json"))
    trials_n = n_trials(args, 12)  # failing variants each cost a full time cap per trial
    variants = [("core 100% (1968)", base), ("core 50%", None, 0.5), ("core 25%", None, 0.25), ("core 10%", None, 0.10),
                ("core 5%", None, 0.05), ("curated 16, not subcomplete", reduced)]
    if args.quick:
        variants = [variants[0], variants[3], variants[-1]]
    rows_n, A, C = 19, 6, 4
    trial_rows, summary = [], []
    for variant in variants:
        label = variant[0]
        for gen in ("wfc", "nwfc"):
            trials = []
            for seed in range(trials_n):
                ts = variant[1] if variant[1] is not None else _subset_tileset(base, variant[2], seed)
                if gen == "wfc":
                    t = bm.wfc_trial(ts, rows_n, rows_n, seed, False, 50)
                else:
                    t = bm.nwfc_trial(ts, A, A, C, seed, False, 200, 15.0)
                t["tileset"] = label
                t["tiles"] = len(ts.tiles)
                trials.append(t)
            row = {"tileset": label, "tiles": trials[0]["tiles"], "generator": gen}
            row.update(bm.aggregate(trials, ["time_s", "contradictions"]))
            if gen == "nwfc":
                failed = [t for t in trials if not t.get("success")]
                row["failed_trials"] = len(failed)
                row["failed_by_preconstraint_share"] = (
                    sum(1 for t in failed if t.get("preconstraint_failures", 0) > 0) / len(failed) if failed else float("nan"))
                spots = {t["failed_at"] for t in failed if t.get("failed_at")}
                row["failed_at_subgrids"] = ";".join(sorted(spots))
            summary.append(row)
            trial_rows += trials
            print(f"  D {label:<28} {gen:>4} success {row['success_rate']:.2f} (CI {row['success_ci_low']:.2f}-{row['success_ci_high']:.2f}) "
                  f"time {row['time_s_mean']:.2f}s contradictions {row['contradictions_mean']:.2f}", flush=True)
    save("exp_d_tileset_size", trial_rows, summary)


# ---------------------------------------------------------------------- E


def exp_e(args):
    ts = Tileset.load(TILESET_PATH)
    seeds = 6 if args.quick else 20 * args.scale
    requests = ["small 1f", "medium 1f"] if args.quick else ["small 1f", "medium 1f", "large 1f", "medium 2f"]
    trial_rows, summary = [], []
    for name in requests:
        floors, counts = REQUESTS[name]
        warm_grid(ts, floors, counts)
        first = bm.run_parallel(bm.zoned_trial, [(ts, counts, floors, s) for s in range(seeds)], workers=args.workers)
        second = bm.run_parallel(bm.zoned_trial, [(ts, counts, floors, s) for s in range(seeds)], workers=args.workers)
        same = sum(1 for a, b in zip(first, second) if a.get("_grid") == b.get("_grid") and a.get("success") and b.get("success"))
        row = {"request": name, "seeds": seeds, "reproduced": same, "reproducible_share": same / seeds}
        row.update({k: v for k, v in bm.aggregate(first, ["time_s"]).items() if k.startswith("diversity") or k == "success_rate"})
        summary.append(row)
        trial_rows += first
        print(f"  E {name:>10}: reproduced {same}/{seeds}; unique {row.get('diversity_unique_share', float('nan')):.2f}, "
              f"mean layout distance {row.get('diversity_mean_distance', float('nan')):.2f}", flush=True)
    # raw N-WFC: no macro plan, so layouts should differ a lot
    first = [bm.nwfc_trial(ts, 8, 8, 4, s) for s in range(seeds)]
    second = [bm.nwfc_trial(ts, 8, 8, 4, s) for s in range(seeds)]
    same = sum(1 for a, b in zip(first, second) if a.get("_grid") == b.get("_grid"))
    row = {"request": "raw N-WFC 25x25", "seeds": seeds, "reproduced": same, "reproducible_share": same / seeds}
    row.update({k: v for k, v in bm.aggregate(first, ["time_s"]).items() if k.startswith("diversity") or k == "success_rate"})
    summary.append(row)
    trial_rows += first
    print(f"  E raw N-WFC: reproduced {same}/{seeds}; unique {row.get('diversity_unique_share', float('nan')):.2f}, "
          f"mean layout distance {row.get('diversity_mean_distance', float('nan')):.2f}", flush=True)
    save("exp_e_seeds", trial_rows, summary)


# ----------------------------------------------------------------- versions


VERSIONS = [("shipped (main)", "94a3619"), ("candidate checkpoint", "6a71f26"), ("current", None)]
_WORKER = r'''
import json, sys, time
root, floors, seeds = sys.argv[1], int(sys.argv[2]), [int(s) for s in sys.argv[3].split(",")]
counts = json.loads(sys.argv[4])
sys.path.insert(0, root + "/src")
from tileset import Tileset
from multi_floor import generate_multi_floor_building
ts = Tileset.load(root + "/data/tileset_core.json")
out = []
for seed in seeds:
    t0 = time.perf_counter()
    try:
        fl = generate_multi_floor_building(ts, num_floors=floors, room_counts=counts, seed=seed)
        out.append({"seed": seed, "ok": 1, "time_s": time.perf_counter() - t0, "grids": [f.grid for f in fl]})
    except Exception as e:
        out.append({"seed": seed, "ok": 0, "time_s": time.perf_counter() - t0, "error": str(e)[:80]})
print(json.dumps(out))
'''


def exp_versions(args):
    from constraints import validate_building
    from floorplan import FloorPlan

    ts = Tileset.load(TILESET_PATH)
    trials_n = n_trials(args, 10)
    names = ["medium 1f", "medium 2f"] if args.quick else ["small 1f", "medium 1f", "large 1f", "medium 2f", "large 2f"]
    tmp = tempfile.mkdtemp(prefix="nwfc_versions_")
    roots = {}
    try:
        for label, commit in VERSIONS:
            if commit is None:
                roots[label] = ROOT
            else:
                path = os.path.join(tmp, commit)
                subprocess.run(["git", "worktree", "add", "-q", path, commit], cwd=ROOT, check=True)
                roots[label] = path
        trial_rows, summary = [], []
        for name in names:
            floors, counts = REQUESTS[name]
            for label, _ in VERSIONS:
                proc = subprocess.run([sys.executable, "-c", _WORKER, roots[label], str(floors),
                                       ",".join(str(s) for s in range(trials_n)), json.dumps(counts)],
                                      capture_output=True, text=True, timeout=7200)
                results = json.loads(proc.stdout.strip().splitlines()[-1])
                trials = []
                for r in results:
                    t = {"version": label, "request_name": name, "seed": r["seed"], "success": r["ok"], "time_s": r["time_s"]}
                    if r["ok"]:
                        plans = [FloorPlan.from_grid(g, ts, i + 1) for i, g in enumerate(r["grids"])]
                        rep = validate_building(plans, counts)
                        shares = [p.share_of("COR", "ENT") for p in plans]
                        hard = [v.constraint for f in rep.floors for v in f.hard_violations] + \
                               [v.constraint for v in rep.building_violations]
                        t.update(valid=int(rep.valid), hard_violations=len(hard), hard_names=";".join(sorted(set(hard))),
                                 quality=rep.quality_score, corridor_max=max(shares), corridor_mean=sum(shares) / len(shares),
                                 cells=plans[0].rows * plans[0].cols)
                    trials.append(t)
                row = {"request": name, "version": label}
                row.update(bm.aggregate(trials, ["time_s", "valid", "hard_violations", "quality", "corridor_max", "cells"]))
                summary.append(row)
                trial_rows += trials
                print(f"  V {name:>10} {label:<22} success {row['success_rate']:.2f} fully valid {row['valid_mean']:.2f} "
                      f"hard violations/building {row['hard_violations_mean']:.1f} corridor max {row['corridor_max_mean']:.2f} "
                      f"time {row['time_s_mean']:.1f}s", flush=True)
        save("exp_versions", trial_rows, summary)
    finally:
        for label, commit in VERSIONS:
            if commit is not None:
                subprocess.run(["git", "worktree", "remove", "--force", os.path.join(tmp, commit)], cwd=ROOT,
                               capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------- main

EXPERIMENTS = {"a": exp_a, "b": exp_b, "c": exp_c, "d": exp_d, "e": exp_e, "versions": exp_versions}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", choices=list(EXPERIMENTS) + ["all"])
    parser.add_argument("--quick", action="store_true", help="fewer trials and sizes (smoke run)")
    parser.add_argument("--scale", type=int, default=1, help="multiply every trial and seed count (default 1; 3 for the 12 Dec 2026 run)")
    parser.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 1),
                        help="processes for the pipeline experiments (timing experiments always use one)")
    args = parser.parse_args()
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "environment.json"), "w") as fh:
        json.dump(bm.environment_info(), fh, indent=2)
    selected = list(EXPERIMENTS) if args.experiment == "all" else [args.experiment]
    for name in selected:
        t0 = time.time()
        print(f"== experiment {name} ==", flush=True)
        EXPERIMENTS[name](args)
        print(f"   done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
