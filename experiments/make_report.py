"""Turn results/*.csv into the markdown tables in docs/BENCHMARKS.md.

    python experiments/make_report.py            # prints the tables
    python experiments/make_report.py --write    # also writes phase2/results/TABLES.md

The narrative in docs/BENCHMARKS.md is written by hand around these tables;
regenerate the tables after re-running experiments/benchmarks.py.
"""

import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")   # Phase 2 data


def load(name):
    path = os.path.join(RESULTS, f"{name}.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def f(row, key, digits=2, scale=1.0, suffix=""):
    try:
        value = float(row[key]) * scale
    except (KeyError, ValueError, TypeError):
        return "n/a"
    if value != value:
        return "n/a"
    return f"{value:.{digits}f}{suffix}"


def pct(row, key):
    return f(row, key, 0, 100.0, "%")


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def ci(row):
    return f"{pct(row, 'success_rate')} ({pct(row, 'success_ci_low')}-{pct(row, 'success_ci_high')})"


def section_a():
    rows = load("exp_a_wfc_vs_nwfc")
    if not rows:
        return ""
    out = ["### A. Standard WFC vs N-WFC\n"]
    for layer2 in ("0", "1"):
        sel = [r for r in rows if r["layer2"] == layer2]
        out.append(f"**Layer-2 room compatibility {'on' if layer2 == '1' else 'off'}**\n")
        out.append(table(
            ["grid", "generator", "success", "time s (mean ± sd)", "p95 s", "contradictions", "peak MiB", "structurally valid", "reachable"],
            [[r["grid"], r["generator"].upper(), ci(r), f"{f(r, 'time_s_mean', 3)} ± {f(r, 'time_s_std', 3)}",
              f(r, "time_s_p95", 3), f(r, "contradictions_mean"), f(r, "peak_kb", 1, 1 / 1024.0),
              pct(r, "structural_valid_mean"), pct(r, "reachable_mean")] for r in sel]))
        out.append("")
    return "\n".join(out)


def section_b():
    rows = load("exp_b_pipeline_scalability")
    if not rows:
        return ""
    return "### B. Full pipeline scalability\n\n" + table(
        ["request", "floors", "success", "passes every hard rule", "time s (mean ± sd)", "p95 s", "first-request grid search s", "corridor max (mean)", "quality /100", "tile grid"],
        [[r["request"], r["floors"], ci(r), pct(r, "valid_mean"), f"{f(r, 'time_s_mean', 1)} ± {f(r, 'time_s_std', 1)}",
          f(r, "time_s_p95", 1), f(r, "grid_search_s", 1), pct(r, "corridor_max_mean"), f(r, "quality_mean", 0),
          f"{f(r, 'grid_rows_mean', 0)}x{f(r, 'grid_cols_mean', 0)}"] for r in rows]) + "\n"


def section_c():
    rows = load("exp_c_constraint_levels")
    if not rows:
        return ""
    return "### C. Constraint levels\n\n" + table(
        ["request", "level", "success", "exact room counts", "passes every hard rule", "hard violations / plan", "time s"],
        [[r["request"], r["level"], ci(r), pct(r, "counts_ok_mean"), pct(r, "valid_mean"),
          f(r, "hard_violations_mean", 1), f(r, "time_s_mean", 2)] for r in rows]) + "\n"


def section_d():
    rows = load("exp_d_tileset_size")
    if not rows:
        return ""
    return "### D. Tileset size (19x19, layer 1)\n\n" + table(
        ["tileset", "tiles", "generator", "success (95% CI)", "time s", "contradictions"],
        [[r["tileset"], r["tiles"], r["generator"].upper(), ci(r), f(r, "time_s_mean", 3), f(r, "contradictions_mean")]
         for r in rows]) + "\n"


def section_e():
    rows = load("exp_e_seeds")
    if not rows:
        return ""
    return "### E. Seeds: reproducibility and diversity\n\n" + table(
        ["request", "seeds", "same seed gives same layout", "distinct layouts", "distinct up to mirroring", "mean layout distance"],
        [[r["request"], r["seeds"], pct(r, "reproducible_share"), pct(r, "diversity_unique_share"),
          pct(r, "diversity_unique_share_up_to_mirror"), f(r, "diversity_mean_distance", 3)] for r in rows]) + "\n"


def section_versions():
    rows = load("exp_versions")
    if not rows:
        return ""
    return "### Same requests, three versions of the generator\n\n" + table(
        ["request", "version", "success", "passes every hard rule", "hard violations / building", "corridor max (mean)", "time s"],
        [[r["request"], r["version"], ci(r), pct(r, "valid_mean"), f(r, "hard_violations_mean", 1),
          pct(r, "corridor_max_mean"), f(r, "time_s_mean", 1)] for r in rows]) + "\n"


def main():
    env_path = os.path.join(RESULTS, "environment.json")
    env = json.load(open(env_path)) if os.path.exists(env_path) else {}
    parts = [f"Environment: Python {env.get('python', '?')}, {env.get('cpu_count', '?')} CPUs, "
             f"commit {env.get('git_commit', '?')}{' (dirty)' if env.get('git_dirty') else ''}.\n",
             section_a(), section_b(), section_c(), section_d(), section_e(), section_versions()]
    text = "\n".join(p for p in parts if p)
    print(text)
    if "--write" in sys.argv:
        with open(os.path.join(RESULTS, "TABLES.md"), "w") as fh:
            fh.write(text)


if __name__ == "__main__":
    main()
