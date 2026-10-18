"""Benchmark library: run generation trials and measure them.

A *trial* is one generation attempt with one seed. Trial functions return a
flat dict of numbers so results can be written straight to CSV and
aggregated. Measured per trial:

* success: did generation return a result (vs. raise / run out of budget)
* time_s: wall-clock time (perf_counter)
* contradictions: for baseline WFC, full-grid restarts; for N-WFC, I-WFC
  restarts plus exterior backtracks
* validity: structural validity, reachability and Layer-2 compatibility rate
  (validity.py); for the zoned pipeline also the layout-rule report from
  constraints.py (hard violations, quality score, corridor share)
* peak memory (separate, opt-in: tracemalloc slows things down)

Aggregation helpers give mean/std/percentiles and Wilson confidence
intervals for success rates; `diversity` measures how different a set of
layouts is. `run_parallel` spreads trials over processes (fork workers,
used only from a single-threaded process; otherwise sequential).

Timing caveat: running trials in parallel on a shared machine perturbs wall
clock times and can trip the generator's own time caps, so timing
experiments should use workers=1.
"""

from __future__ import annotations

import math
import os
import platform
import random
import statistics
import subprocess
import time
import tracemalloc
from typing import Callable, Dict, Iterable, List, Optional, Sequence

from parallel import run_parallel  # noqa: F401  (re-exported: experiments import it from here)

# ---------------------------------------------------------------- utilities


def environment_info() -> Dict[str, object]:
    """Where and with what a benchmark ran (goes next to every result)."""
    def git(*args):
        try:
            return subprocess.run(["git", *args], capture_output=True, text=True, timeout=10,
                                  cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
        except Exception:
            return ""
    import numpy
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "numpy": numpy.__version__,
        "git_commit": git("rev-parse", "--short", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
    }


def summarize(values: Sequence[float]) -> Dict[str, float]:
    """mean/std/median/p95/min/max of a list (NaN-safe for empty input)."""
    xs = sorted(v for v in values if v == v)
    if not xs:
        nan = float("nan")
        return {"n": 0, "mean": nan, "std": nan, "median": nan, "p95": nan, "min": nan, "max": nan}
    p95 = xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)]
    return {"n": len(xs), "mean": statistics.fmean(xs), "std": statistics.stdev(xs) if len(xs) > 1 else 0.0,
            "median": statistics.median(xs), "p95": p95, "min": xs[0], "max": xs[-1]}


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple:
    """95% Wilson score interval for a success rate (sane at 0/n and n/n)."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def peak_memory_kb(fn: Callable[[], object]) -> float:
    """Peak Python-allocated memory (KiB) while running `fn` (tracemalloc)."""
    tracemalloc.start()
    try:
        fn()
        return tracemalloc.get_traced_memory()[1] / 1024.0
    finally:
        tracemalloc.stop()


def diversity(grids: Sequence[Sequence[Sequence[str]]]) -> Dict[str, float]:
    """How different are these layouts (all the same dimensions)?

    unique_share: distinct layouts / layouts.
    unique_share_up_to_mirror: the same, counting a layout and its mirror
    images (flipped rows and/or columns) as one.
    mean_distance: mean pairwise normalised Hamming distance between the
    grids (fraction of cells whose label differs; 0 = identical)."""
    n = len(grids)
    if n < 2:
        return {"unique_share": 1.0 if n else float("nan"), "unique_share_up_to_mirror": 1.0 if n else float("nan"),
                "mean_distance": float("nan")}
    flat = [tuple(cell for row in g for cell in row) for g in grids]
    mirrored = len({min(_mirror_variants(g)) for g in grids})
    total, pairs = 0.0, 0
    for i in range(n):
        for j in range(i + 1, n):
            if len(flat[i]) != len(flat[j]):
                continue
            total += sum(a != b for a, b in zip(flat[i], flat[j])) / len(flat[i])
            pairs += 1
    return {"unique_share": len(set(flat)) / n, "unique_share_up_to_mirror": mirrored / n,
            "mean_distance": total / pairs if pairs else float("nan")}


def _mirror_variants(grid):
    """The four mirror images (none, rows, columns, both) of a grid, flattened."""
    rows = [tuple(r) for r in grid]
    out = []
    for fr in (False, True):
        for fc in (False, True):
            g = rows[::-1] if fr else rows
            g = [r[::-1] for r in g] if fc else g
            out.append(tuple(cell for r in g for cell in r))
    return out


def room_type_grid(tile_id_grid, tileset) -> List[List[str]]:
    return [[tileset.tiles[t].room_type for t in row] for row in tile_id_grid]


# ------------------------------------------------------------------ trials


def _validity_fields(grid, tileset) -> Dict[str, object]:
    from validity import validate
    report = validate(grid, tileset)
    return {
        "structural_valid": int(report.structural_valid),
        "reachable": int(report.functional_solvable),
        "compat_rate": report.constraint_satisfaction_rate,
    }


def wfc_trial(tileset, rows: int, cols: int, seed: int, enforce_layer2: bool = False,
              max_restarts: int = 50, measure_memory: bool = False) -> Dict[str, object]:
    """Baseline WFC on a rows x cols grid."""
    from wfc_core import WFCGrid, solve

    random.seed(seed)
    grid = WFCGrid(rows=rows, cols=cols, tileset=tileset, enforce_layer2=enforce_layer2)
    out: Dict[str, object] = {"generator": "wfc", "rows": rows, "cols": cols, "seed": seed,
                              "layer2": int(enforce_layer2)}
    if measure_memory:
        tracemalloc.start()
    t0 = time.perf_counter()
    try:
        ids, restarts = solve(grid, max_restarts=max_restarts)
        out.update(success=1, contradictions=restarts)
        out.update(_validity_fields(ids, tileset))
        out["_grid"] = room_type_grid(ids, tileset)
        out["_tiles"] = ids
    except RuntimeError:
        out.update(success=0, contradictions=max_restarts)
    out["time_s"] = time.perf_counter() - t0
    if measure_memory:
        out["peak_kb"] = tracemalloc.get_traced_memory()[1] / 1024.0
        tracemalloc.stop()
    return out


def nwfc_trial(tileset, A: int, B: int, C: int, seed: int, enforce_layer2: bool = False,
               max_exterior_backtracks: int = 200, max_time_seconds: Optional[float] = 60.0,
               measure_memory: bool = False) -> Dict[str, object]:
    """N-WFC on an A x B arrangement of C x C subgrids (no macro plan)."""
    from nwfc import NWFCError, solve_nwfc

    random.seed(seed)
    rows, cols = A * (C - 1) + 1, B * (C - 1) + 1
    out: Dict[str, object] = {"generator": "nwfc", "rows": rows, "cols": cols, "seed": seed,
                              "layer2": int(enforce_layer2)}
    if measure_memory:
        tracemalloc.start()
    t0 = time.perf_counter()
    try:
        result = solve_nwfc(tileset, A=A, B=B, C=C, enforce_layer2=enforce_layer2,
                            max_exterior_backtracks=max_exterior_backtracks, max_time_seconds=max_time_seconds)
        out.update(success=1, contradictions=result.total_restarts + result.exterior_backtracks,
                   subgrid_restarts=result.total_restarts, exterior_backtracks=result.exterior_backtracks,
                   preconstraint_failures=_preconstraint_failures(result.events))
        out.update(_validity_fields(result.global_grid, tileset))
        out["_grid"] = room_type_grid(result.global_grid, tileset)
        out["_tiles"] = result.global_grid
    except NWFCError as exc:
        # where and why it gave up, from the recorded contradiction history
        out.update(success=0, contradictions=float("nan"), exterior_backtracks=exc.exterior_backtracks,
                   failed_at=f"{exc.at[0]},{exc.at[1]}" if exc.at else "",
                   failure_kind="time" if "time budget" in str(exc) else "backtrack_budget",
                   preconstraint_failures=_preconstraint_failures(exc.events))
    except RuntimeError:
        out.update(success=0, contradictions=float("nan"))
    out["time_s"] = time.perf_counter() - t0
    if measure_memory:
        out["peak_kb"] = tracemalloc.get_traced_memory()[1] / 1024.0
        tracemalloc.stop()
    return out


def _preconstraint_failures(events) -> int:
    """How many backtracks were because a subgrid's inherited edges were
    already contradictory before it made any choice (the symptom of a tileset
    that is not subcomplete)."""
    return sum("before any collapse" in ev.get("error", "") for ev in events)


def zoned_trial(tileset, room_counts: Dict[str, int], num_floors: int, seed: int) -> Dict[str, object]:
    """The full pipeline (macro planner + N-WFC + repair) for a building,
    then every layout rule re-checked independently by constraints.py."""
    from constraints import validate_building
    from floorplan import FloorPlan
    from multi_floor import generate_multi_floor_building

    out: Dict[str, object] = {"generator": "zoned", "floors": num_floors, "seed": seed,
                              "request": ",".join(f"{k}{v}" for k, v in sorted(room_counts.items()))}
    t0 = time.perf_counter()
    try:
        floors = generate_multi_floor_building(tileset, num_floors=num_floors, room_counts=room_counts, seed=seed)
    except Exception:
        out.update(success=0, time_s=time.perf_counter() - t0)
        return out
    out["time_s"] = time.perf_counter() - t0
    plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
    report = validate_building(plans, room_counts)
    hard = [v.constraint for f in report.floors for v in f.hard_violations] \
        + [v.constraint for v in report.building_violations]
    shares = [p.share_of("COR", "ENT") for p in plans]
    out.update(
        success=1,
        grid_rows=plans[0].rows, grid_cols=plans[0].cols,
        valid=int(report.valid), hard_violations=len(hard), hard_names=";".join(sorted(set(hard))),
        quality=report.quality_score,
        corridor_max=max(shares), corridor_mean=sum(shares) / len(shares),
        counts_ok=int(not any(v.constraint.endswith("room_counts") for v in
                              [v for f in report.floors for v in f.violations] + report.building_violations)),
    )
    out["_grid"] = [room_type_grid(f.grid, tileset) for f in floors][0]
    return out


# ------------------------------------------------------------- aggregation


def aggregate(trials: Iterable[Dict[str, object]], keys: Sequence[str]) -> Dict[str, object]:
    """One summary row for a group of trials: success rate with CI, and
    mean/std of the numeric `keys` over the *successful* trials."""
    trials = list(trials)
    ok = [t for t in trials if t.get("success")]
    lo, hi = wilson_interval(len(ok), len(trials))
    row: Dict[str, object] = {"trials": len(trials), "success_rate": len(ok) / len(trials) if trials else float("nan"),
                              "success_ci_low": lo, "success_ci_high": hi}
    for key in keys:
        s = summarize([float(t[key]) for t in ok if key in t])
        row[f"{key}_mean"], row[f"{key}_std"], row[f"{key}_p95"] = s["mean"], s["std"], s["p95"]
    grids = [t["_grid"] for t in ok if "_grid" in t]
    if len(grids) > 1:
        row.update({f"diversity_{k}": v for k, v in diversity(grids).items()})
    return row


def strip_private(trials: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    """Drop bulky `_`-prefixed fields (e.g. the layout grid) before saving."""
    return [{k: v for k, v in t.items() if not k.startswith("_")} for t in trials]


def write_csv(path: str, rows: Sequence[Dict[str, object]]) -> None:
    import csv
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fields: List[str] = []
    for row in rows:
        for k in row:
            if k not in fields:
                fields.append(k)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
