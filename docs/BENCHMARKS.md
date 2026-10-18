# Benchmarks

Everything here was produced by `python experiments/benchmarks.py all` on one
machine (Python 3.14.7, 16 CPUs, commit `1d74169`, clean tree) and rendered by
`experiments/make_report.py`. Raw per-trial data is in `results/*_trials.csv`; plots are
`results/exp_a_wfc_vs_nwfc.png` and `results/exp_b_pipeline_scalability.png`.

## How to read these numbers

* **Every layout is judged by `constraints.py`**, which re-checks the finished tile grid
  independently of the generator's own checks (see `docs/ARCHITECTURE.md`). "Passes every hard
  rule" means zero hard violations: room counts, rectangular rooms, living room on the edge,
  one connected corridor, corridor at most 24%, staircase touches corridor only, uniform and
  flush bathrooms, contact rules, reachability, and (for buildings) staircase alignment and
  total counts.
* **Trials**: 20 per configuration for A, C and E; 12 for D; 10 for B and the version comparison.
  Success rates carry 95% Wilson intervals; with 10 trials an observed 100% still allows a true
  rate as low as about 72%.
* **Time**: A is timed single-process. B, C, E and the version comparison use parallel workers
  (6), so their times are somewhat inflated and only comparable within a table. The one-off grid
  search for a new request is measured separately ("first-request grid search").
* **Limits of this evidence**: one machine, one tileset, one author writing both the rules
  and the checker (the code is independent, the intent is not), and small trial counts.

### A. Standard WFC vs N-WFC

**Layer-2 room compatibility off**

| grid | generator | success | time s (mean ± sd) | p95 s | contradictions | peak MiB | structurally valid | reachable |
|---|---|---|---|---|---|---|---|---|
| 7x7 | WFC | 100% (84%-100%) | 0.037 ± 0.001 | 0.039 | 0.00 | 0.7 | 100% | 50% |
| 7x7 | NWFC | 100% (84%-100%) | 0.090 ± 0.003 | 0.092 | 0.00 | 5.5 | 100% | 80% |
| 10x10 | WFC | 100% (84%-100%) | 0.090 ± 0.005 | 0.101 | 0.00 | 1.3 | 100% | 60% |
| 10x10 | NWFC | 100% (84%-100%) | 0.200 ± 0.004 | 0.204 | 0.00 | 5.5 | 100% | 65% |
| 13x13 | WFC | 100% (84%-100%) | 0.165 ± 0.001 | 0.167 | 0.00 | 1.8 | 100% | 40% |
| 13x13 | NWFC | 100% (84%-100%) | 0.351 ± 0.003 | 0.357 | 0.00 | 5.5 | 100% | 40% |
| 16x16 | WFC | 100% (84%-100%) | 0.265 ± 0.002 | 0.269 | 0.00 | 2.4 | 100% | 30% |
| 16x16 | NWFC | 100% (84%-100%) | 0.548 ± 0.005 | 0.555 | 0.00 | 5.5 | 100% | 40% |
| 19x19 | WFC | 100% (84%-100%) | 0.390 ± 0.003 | 0.395 | 0.00 | 2.7 | 100% | 15% |
| 19x19 | NWFC | 100% (84%-100%) | 0.791 ± 0.006 | 0.800 | 0.00 | 5.5 | 100% | 15% |
| 25x25 | WFC | 100% (84%-100%) | 0.708 ± 0.004 | 0.714 | 0.00 | 3.7 | 100% | 15% |
| 25x25 | NWFC | 100% (84%-100%) | 1.401 ± 0.009 | 1.410 | 0.00 | 5.5 | 100% | 20% |
| 31x31 | WFC | 100% (84%-100%) | 1.143 ± 0.009 | 1.156 | 0.00 | 4.6 | 100% | 5% |
| 31x31 | NWFC | 100% (84%-100%) | 2.167 ± 0.012 | 2.190 | 0.00 | 5.5 | 100% | 0% |
| 37x37 | WFC | 100% (84%-100%) | 1.683 ± 0.009 | 1.698 | 0.00 | 5.4 | 100% | 0% |
| 37x37 | NWFC | 100% (84%-100%) | 3.133 ± 0.014 | 3.155 | 0.00 | 5.5 | 100% | 5% |
| 46x46 | WFC | 100% (84%-100%) | 2.728 ± 0.011 | 2.747 | 0.00 | 7.2 | 100% | 0% |
| 46x46 | NWFC | 100% (84%-100%) | 4.874 ± 0.015 | 4.897 | 0.00 | 5.5 | 100% | 0% |

**Layer-2 room compatibility on**

| grid | generator | success | time s (mean ± sd) | p95 s | contradictions | peak MiB | structurally valid | reachable |
|---|---|---|---|---|---|---|---|---|
| 7x7 | WFC | 100% (84%-100%) | 0.145 ± 0.007 | 0.154 | 0.00 | 0.3 | 100% | 90% |
| 7x7 | NWFC | 100% (84%-100%) | 0.173 ± 0.008 | 0.177 | 0.00 | 5.2 | 100% | 85% |
| 10x10 | WFC | 100% (84%-100%) | 0.356 ± 0.010 | 0.374 | 0.00 | 0.8 | 100% | 60% |
| 10x10 | NWFC | 100% (84%-100%) | 0.397 ± 0.006 | 0.403 | 0.00 | 5.2 | 100% | 70% |
| 13x13 | WFC | 100% (84%-100%) | 0.660 ± 0.014 | 0.683 | 0.00 | 1.1 | 100% | 50% |
| 13x13 | NWFC | 100% (84%-100%) | 0.706 ± 0.009 | 0.721 | 0.00 | 5.2 | 100% | 50% |
| 16x16 | WFC | 100% (84%-100%) | 1.053 ± 0.027 | 1.091 | 0.00 | 1.8 | 100% | 35% |
| 16x16 | NWFC | 100% (84%-100%) | 1.114 ± 0.017 | 1.139 | 0.00 | 5.2 | 100% | 50% |
| 19x19 | WFC | 100% (84%-100%) | 1.537 ± 0.028 | 1.581 | 0.00 | 2.0 | 100% | 25% |
| 19x19 | NWFC | 100% (84%-100%) | 1.605 ± 0.018 | 1.626 | 0.00 | 5.2 | 100% | 30% |
| 25x25 | WFC | 100% (84%-100%) | 2.792 ± 0.048 | 2.869 | 0.00 | 3.0 | 100% | 15% |
| 25x25 | NWFC | 100% (84%-100%) | 2.866 ± 0.011 | 2.880 | 0.00 | 5.2 | 100% | 30% |
| 31x31 | WFC | 100% (84%-100%) | 4.399 ± 0.043 | 4.466 | 0.00 | 3.7 | 100% | 15% |
| 31x31 | NWFC | 100% (84%-100%) | 4.489 ± 0.024 | 4.515 | 0.00 | 5.2 | 100% | 25% |
| 37x37 | WFC | 100% (84%-100%) | 6.381 ± 0.048 | 6.433 | 0.00 | 4.5 | 100% | 0% |
| 37x37 | NWFC | 100% (84%-100%) | 6.490 ± 0.035 | 6.560 | 0.00 | 5.2 | 100% | 10% |
| 46x46 | WFC | 100% (84%-100%) | 10.218 ± 0.104 | 10.365 | 0.00 | 6.1 | 100% | 0% |
| 46x46 | NWFC | 100% (84%-100%) | 10.281 ± 0.047 | 10.351 | 0.00 | 5.3 | 100% | 0% |

**What A shows.** Neither algorithm ever hit a contradiction, at any size, with or without
Layer-2 compatibility, so there was no restart for nesting to save: both succeed in 100% of
trials. N-WFC is about **2.0x slower** than baseline WFC with edge matching only (1.8x to 2.4x)
and **1.06x** with Layer 2 on (the Layer-2 work dominates). Where N-WFC does win is **memory**:
about 5.2 to 5.5 MiB at every size, against baseline growing from 0.3 to 7.2 MiB, crossing over
around 40x40 cells. So on this tileset the base paper's speed advantage does not appear; the
advantage here is bounded memory, and, from experiment D, the ability to stay inside
subcomplete tilesets. Separately, the raw tile outputs are poor floor plans: the share of
layouts in which every room is reachable from an entrance falls from 50 to 80% at 7x7 to 0 to 5%
from 31x31 upward. That is why the macro planner and repair stages exist.

### C. Constraint levels

| request | level | success | exact room counts | passes every hard rule | hard violations / plan | time s |
|---|---|---|---|---|---|---|
| medium 1f | L0 tiles only | 100% (84%-100%) | 0% | 0% | 238.8 | 1.43 |
| medium 1f | L1 + room compatibility | 100% (84%-100%) | 0% | 0% | 300.1 | 2.92 |
| medium 1f | L2 exact counts | 100% (84%-100%) | 100% | 0% | 9.9 | 4.07 |
| medium 1f | L3 all layout rules | 100% (84%-100%) | 100% | 100% | 0.0 | 0.62 |
| medium 2f | L2 exact counts | 100% (84%-100%) | 100% | 0% | 6.2 | 0.83 |
| medium 2f | L3 all layout rules | 100% (84%-100%) | 100% | 100% | 0.0 | 1.69 |

**What C shows.** Each level buys something specific. Tile rules alone (L0, L1) produce
structurally valid grids with the wrong rooms (hundreds of rule violations per plan). Exact room
counts (L2, rule layer off) get the counts right in every trial but still break about 6 to 10 hard
rules per plan. Only the full rule layer (L3) produces plans that pass every check, at a modest
cost in time: faster than L2 on the 1-floor request (0.6 s against 4.1 s, because L2 skips grid
growth and re-plans badly) and about twice as slow on the 2-floor request (1.7 s against 0.8 s).

### D. Tileset size (19x19, layer 1)

| tileset | tiles | generator | success (95% CI) | time s | contradictions |
|---|---|---|---|---|---|
| core 100% (1968) | 1968 | WFC | 100% (76%-100%) | 0.402 | 0.00 |
| core 100% (1968) | 1968 | NWFC | 100% (76%-100%) | 0.813 | 0.00 |
| core 50% | 984 | WFC | 100% (76%-100%) | 0.193 | 0.00 |
| core 50% | 984 | NWFC | 100% (76%-100%) | 0.312 | 0.00 |
| core 25% | 492 | WFC | 100% (76%-100%) | 0.100 | 0.00 |
| core 25% | 492 | NWFC | 100% (76%-100%) | 0.137 | 0.00 |
| core 10% | 196 | WFC | 100% (76%-100%) | 0.052 | 0.00 |
| core 10% | 196 | NWFC | 100% (76%-100%) | 0.056 | 0.00 |
| core 5% | 98 | WFC | 100% (76%-100%) | 0.045 | 0.33 |
| core 5% | 98 | NWFC | 83% (55%-95%) | 0.035 | 0.10 |
| curated 16, not subcomplete | 16 | WFC | 100% (76%-100%) | 0.017 | 0.00 |
| curated 16, not subcomplete | 16 | NWFC | 0% (0%-24%) | n/a | n/a |

**What D shows.** Both generators are robust down to 10% of the tiles. At 5% of the tiles
N-WFC fails in 17% of trials (baseline 0%), and on the curated 16-tile set that lacks
subcompleteness N-WFC fails in **every** trial while baseline WFC succeeds. The recorded
contradiction history makes the cause concrete: every one of those failures is a subgrid that was
already contradictory before it made a single choice (inherited edges no tile can satisfy), the
exact failure the base paper's subcompleteness condition exists to rule out.

### B. Full pipeline scalability

| request | floors | success | passes every hard rule | time s (mean ± sd) | p95 s | first-request grid search s | corridor max (mean) | quality /100 | tile grid |
|---|---|---|---|---|---|---|---|---|---|
| small 1f | 1 | 100% (72%-100%) | 100% | 0.6 ± 0.1 | 0.7 | 0.9 | 18% | 75 | 25x19 |
| medium 1f | 1 | 100% (72%-100%) | 100% | 0.7 ± 0.0 | 0.7 | 1.0 | 16% | 73 | 22x28 |
| large 1f | 1 | 100% (72%-100%) | 100% | 1.3 ± 0.1 | 1.4 | 2.7 | 20% | 76 | 25x37 |
| medium 2f | 2 | 100% (72%-100%) | 100% | 1.9 ± 0.2 | 2.1 | 13.5 | 21% | 72 | 22x28 |
| large 2f | 2 | 100% (72%-100%) | 80% | 6.0 ± 4.8 | 19.1 | 24.9 | 22% | 76 | 31x34 |
| dense 2f | 2 | 100% (72%-100%) | 80% | 4.6 ± 1.3 | 6.5 | 14.6 | 24% | 78 | 37x28 |
| large 3f | 3 | 100% (72%-100%) | 100% | 2.8 ± 0.2 | 3.0 | 21.3 | 22% | 72 | 22x28 |

**What B shows.** Warm-cache generation takes 0.6 to 6 s per building, from a small
1-floor request to a 3-floor building, with no generation failures in any trial. Two mixes
(large 2-floor and dense 2-floor) pass every hard rule in 80% of buildings; every failure
there is the corridor cap and nothing else (never a wrong room count or a broken connectivity
rule): three of the four failing buildings exceed it by 0.3 to 0.4 points, one dense building
reaches 31%. The first request for a request the generator has not seen pays a one-off
grid search (1 to 25 s here), cached on disk afterwards.

### E. Seeds: reproducibility and diversity

| request | seeds | same seed gives same layout | distinct layouts | distinct up to mirroring | mean layout distance |
|---|---|---|---|---|---|
| small 1f | 20 | 100% | 65% | 40% | 0.569 |
| medium 1f | 20 | 100% | 65% | 40% | 0.552 |
| large 1f | 20 | 100% | 60% | 30% | 0.573 |
| medium 2f | 20 | 100% | 75% | 75% | 0.575 |
| raw N-WFC 25x25 | 20 | 100% | 100% | 100% | 0.752 |

**What E shows.** Reproducibility is exact: the same seed gave the same layout in every case.
Diversity was the weak spot. The first run of this experiment (before the diversity changes)
produced only 15 to 20% distinct layouts across 20 seeds, i.e. three or four plans per request.
The generator now mirrors each building at random, shuffles suite order and picks at random among
acceptable plans; the table is after those changes. About 60 to 65% of seeds now give a
distinct layout, but **counting a layout and its mirror image as one, only 30 to 40% are distinct**
for the single-floor requests (75% for the 2-floor one). Raw N-WFC, with no layout rules, is 100%
distinct. The rules leave only a handful of valid arrangements per request, so diversity and rule
compliance trade off directly.

### Same requests, three versions of the generator

| request | version | success | passes every hard rule | hard violations / building | corridor max (mean) | time s |
|---|---|---|---|---|---|---|
| small 1f | shipped (main) | 100% (72%-100%) | 0% | 4.9 | 21% | 0.2 |
| small 1f | candidate checkpoint | 100% (72%-100%) | 0% | 5.1 | 28% | 0.3 |
| small 1f | current | 100% (72%-100%) | 100% | 0.0 | 18% | 0.4 |
| medium 1f | shipped (main) | 100% (72%-100%) | 0% | 7.3 | 24% | 0.4 |
| medium 1f | candidate checkpoint | 100% (72%-100%) | 0% | 6.9 | 24% | 0.4 |
| medium 1f | current | 100% (72%-100%) | 100% | 0.0 | 16% | 0.5 |
| large 1f | shipped (main) | 100% (72%-100%) | 0% | 11.3 | 15% | 0.4 |
| large 1f | candidate checkpoint | 100% (72%-100%) | 0% | 10.2 | 15% | 0.5 |
| large 1f | current | 100% (72%-100%) | 100% | 0.0 | 20% | 1.0 |
| medium 2f | shipped (main) | 100% (72%-100%) | 0% | 12.8 | 25% | 10.2 |
| medium 2f | candidate checkpoint | 100% (72%-100%) | 0% | 13.4 | 29% | 5.2 |
| medium 2f | current | 100% (72%-100%) | 100% | 0.0 | 21% | 1.4 |
| large 2f | shipped (main) | 90% (60%-98%) | 0% | 18.0 | 33% | 17.4 |
| large 2f | candidate checkpoint | 100% (72%-100%) | 0% | 17.0 | 17% | 2.1 |
| large 2f | current | 100% (72%-100%) | 80% | 0.2 | 22% | 7.5 |

**What the version comparison shows.** The same requests, three generators, one checker. The
shipped code (`main`) produced layouts that pass every hard rule in **0%** of buildings, with 5
to 18 hard violations per building, and failed outright in 10% of the large 2-floor trials. The
candidate checkpoint (the first commit on this branch) was no better on rules (0%), though
faster on the 2-floor requests. The current code passes in 100% of buildings on every request
except the large 2-floor one (80%, corridor cap overruns of 0.3 points), in 0.4 to 7.5 s: faster
than the shipped code on the 2-floor requests and slower on the large 1-floor one (1.0 s against 0.4 s).

## Known weaknesses these experiments expose

1. **Dense requests exceed the corridor cap** (6 bedrooms with 7 bathrooms; 5 with 5 over 2
   floors with balconies) in a minority of buildings, usually by a fraction of a point but, in
   one dense trial here, by a lot (31%).
2. **Layout diversity is limited by the rules**, as above.
3. **First-request latency** of up to about 25 s for a new multi-floor request (cacheable; a
   pre-computed cache for common requests would remove it).
4. **N-WFC is not faster than baseline WFC on this tileset**; its advantage here is memory.
5. `tests/test_new_features.py` still has two stale tests (kitchen share, balcony area ratio).

## Reproduce

```bash
pip install -r requirements-dev.txt
python experiments/benchmarks.py all            # ~50 min; add --quick for a smoke run
python experiments/make_report.py --write       # tables -> results/TABLES.md
python experiments/make_animation.py            # GIFs -> docs/media
```

Experiment A and D do not depend on the planner; B, C, E and the version comparison do. The
version comparison checks out the two older commits into temporary git worktrees, so it needs a
full clone.
