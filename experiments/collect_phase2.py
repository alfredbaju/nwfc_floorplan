"""Collect the Phase 2 evidence for the final report into phase2/results/.

    python experiments/collect_phase2.py environment   # machine, Python, packages, commit, data files -> environment_full.json
    python experiments/collect_phase2.py code          # lines of code and the test inventory        -> code_metrics.csv, tests_inventory.csv
    python experiments/collect_phase2.py index         # every data file, its rows and what it supports -> DATA_INDEX.md

The numbers themselves come from the experiment scripts (benchmarks.py, full_space_sweep.py, room_shares.py, ...), which also write
into phase2/results/ (override with NWFC_RESULTS_DIR). Nothing here changes a Phase 1 file.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata as md
import json
import os
import platform
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
OUT = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
os.makedirs(OUT, exist_ok=True)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:   # noqa: BLE001
        return ""


def environment():
    cpu = ""
    with open("/proc/cpuinfo") as fh:
        for line in fh:
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    mem = ""
    with open("/proc/meminfo") as fh:
        mem = fh.readline().split(":", 1)[1].strip()
    pkgs = {}
    for name in ("numpy", "matplotlib", "pillow", "streamlit", "fastapi", "uvicorn", "pydantic", "pytest", "scipy", "pandas"):
        try:
            pkgs[name] = md.version(name)
        except md.PackageNotFoundError:
            pass
    from zoning import GRID_CACHE_VERSION
    from tileset import Tileset
    ts_path = os.path.join(ROOT, "data", "tileset_core.json")
    ts = Tileset.load(ts_path)
    cache = json.load(open(os.path.join(ROOT, "data", "grid_cache_prebuilt.json")))
    refused = json.load(open(os.path.join(ROOT, "data", "unsupported_requests.json")))
    info = {
        "collected": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "os": platform.platform(), "cpu": cpu, "logical_cpus": os.cpu_count(), "memory": mem,
        "python": platform.python_version(), "packages": pkgs,
        "git_commit": _git("rev-parse", "--short", "HEAD"), "git_dirty_files": len(_git("status", "--short").splitlines()),
        "tileset": {"file": "data/tileset_core.json", "sha256_16": _sha(ts_path), "tiles": len(ts.tiles) if hasattr(ts, "tiles") else None},
        "scorer": {"file": "data/context_scorer.npz", "bytes": os.path.getsize(os.path.join(ROOT, "data", "context_scorer.npz")),
                   "sha256_16": _sha(os.path.join(ROOT, "data", "context_scorer.npz"))},
        "grid_cache": {"version": GRID_CACHE_VERSION, "prebuilt_entries": len(cache.get("entries", cache)) if isinstance(cache, dict) else len(cache)},
        "refused_mixes": len(refused),
    }
    with open(os.path.join(OUT, "environment_full.json"), "w") as fh:
        json.dump(info, fh, indent=2)
    print(json.dumps(info, indent=2))


def _code_lines(path):
    n = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            t = line.strip()
            if t and not t.startswith("#"):
                n += 1
    return n


def code():
    rows = []
    for area in ("src", "tests", "experiments", "docs/tools"):
        base = os.path.join(ROOT, area)
        for name in sorted(os.listdir(base)):
            if name.endswith(".py"):
                rows.append([area, name, _code_lines(os.path.join(base, name))])
    rows.append(["root", "app.py", _code_lines(os.path.join(ROOT, "app.py"))])
    with open(os.path.join(OUT, "code_metrics.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["area", "file", "code_lines"])
        w.writerows(rows)
    totals = {}
    for a, _, n in rows:
        totals[a] = totals.get(a, 0) + n
    # the test inventory: tests per file from pytest's own collection (parametrised cases counted separately)
    res = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True, text=True, timeout=300)
    per = {}
    for line in res.stdout.splitlines():
        m = re.match(r"(tests/[\w]+\.py)::", line)
        if m:
            per[m.group(1)] = per.get(m.group(1), 0) + 1
    with open(os.path.join(OUT, "tests_inventory.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["test_file", "collected_tests"])
        for k in sorted(per):
            w.writerow([k, per[k]])
    print("code lines by area:", totals)
    print("collected tests:", sum(per.values()), "in", len(per), "files")


DESCRIPTIONS = {
    "exp_a_wfc_vs_nwfc": "Benchmark A: baseline WFC against N-WFC over grid sizes, with and without Layer 2 (time, memory, contradictions, reachability).",
    "exp_b_pipeline_scalability": "Benchmark B: full pipeline over seven requests (time, rule pass rate, corridor share, quality).",
    "exp_c_constraint_levels": "Benchmark C: effect of each constraint level.",
    "exp_d_tileset_size": "Benchmark D: tile-set size and subcompleteness.",
    "exp_e_seeds": "Benchmark E: reproducibility and diversity over seeds.",
    "exp_versions": "Shipped code, candidate checkpoint and current code on the same requests.",
    "exp_scorer_ablation": "Learned scorer on and off, same seeds.",
    "room_shares": "Share of each floor taken by each room type, large two-floor request.",
    "full_space_first_attempt": "Every 886 requests of the 23 Oct supported set x 3 seeds, one library attempt, no retry.",
    "full_space_app": "The same 886 requests through the app's path (one click, 50 s budget), first run.",
    "full_space_recheck": "Recheck of the requests that failed the first app run.",
    "full_space_app_second_pass": "Second full pass over the 844 requests still supported, other random seeds.",
    "extended_space_app": "80-request sample outside the grid cache, before the scope was closed (historical).",
    "living_rooms_app": "One-floor requests with 2 to 4 living rooms through the app's path, cold grid cache.",
    "living_rooms_recheck": "Recheck of the living-room requests that failed.",
    "living_rooms_second_pass": "Second full pass over the supported living-room requests.",
    "reproducibility_table": "Seed and share code of every building figure in the reports.",
    "failure_breakdown": "Which hard rule broke, for every first-attempt failure of the whole-space sweep.",
    "api_latency": "Latency of the REST API per request class and concurrency level.",
    "resource_usage": "Peak memory and CPU of the app's worker pool and the API during heavy requests.",
    "environment": "Machine and settings of the benchmark run (written by benchmarks.py).",
    "environment_full": "Machine, Python, package versions, commit and data-file hashes.",
    "code_metrics": "Lines of code per module.",
    "tests_inventory": "Collected tests per test file.",
    "e1_time_vs_size": "E1: baseline WFC and N-WFC time against grid size (5x5 to 46x46), the raw solver.",
    "e2_backtracking_rate": "E2: restarts and backtracks of baseline WFC and N-WFC (interior and exterior).",
    "e3_solvability": "E3: generation success, backtracks, functional solvability and constraint satisfaction under three tile-set conditions.",
    "e4_case_studies": "E4: five generated plans with their structural, solvability and constraint results (the .md and the plan images).",
    "e5_ablation": "E5: WFC or N-WFC on a reduced or a subcomplete tile set.",
    "TABLES": "All benchmark tables (generated by make_report.py).",
    "FULL_SPACE": "Whole-space sweep summary (generated by full_space_sweep.py summary).",
}


def index():
    lines = ["# Phase 2 data index (generated by `experiments/collect_phase2.py index`)", "",
             "Everything the final report and paper need from measurements. Phase 1 data stays in `results/` and `data/generated/` unchanged. "
             "Screenshots and exports for the appendix are in `phase2/screenshots/` (with `MANIFEST.md`); the numbers are discussed in `phase2/docs/BENCHMARKS.md`.", "",
             "| file | rows | what it is |", "|---|---|---|"]
    for dirpath, _, files in sorted(os.walk(OUT)):
        for name in sorted(files):
            if name == "DATA_INDEX.md":
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, OUT)
            stem = os.path.splitext(name)[0].replace("_trials", "")
            rows = ""
            if name.endswith(".csv"):
                with open(path, newline="") as fh:
                    rows = str(max(0, sum(1 for _ in fh) - 1))
            desc = DESCRIPTIONS.get(stem, "")
            if name.endswith("_trials.csv"):
                desc = "One row per trial of: " + desc
            if "e1_e5" in rel:
                desc = desc or ("E4 case-study plan image." if "e4_case_studies" in rel else "E1-E5 experiment output.")
            lines.append(f"| `{rel}` | {rows} | {desc} |")
    with open(os.path.join(OUT, "DATA_INDEX.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    {"environment": environment, "code": code, "index": index}[sys.argv[1] if len(sys.argv) > 1 else "index"]()
