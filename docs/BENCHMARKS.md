# Benchmarks

Everything here was produced by `python experiments/benchmarks.py` (all experiments re-run on 12-13 Dec 2026 with larger trial counts (`--scale`), one machine, Python 3.15.2, 16 CPUs,
commit `d304b66` plus the uncommitted work of that session) and rendered by `experiments/make_report.py --write` into `results/TABLES.md`. Raw per-trial data is in
`results/*_trials.csv`; plots are `results/exp_a_wfc_vs_nwfc.png` and `results/exp_b_pipeline_scalability.png`.
The earlier tables (18 Oct, N-WFC about 2x slower) are replaced: the slowdown was traced to one inefficient
step of our own (`_weighted_shuffle` in `src/nwfc.py`) and fixed on 8 Dec, and the generator itself was improved
(logbook 13.35 and 13.37).

## How to read these numbers

* **Every layout is judged by `constraints.py`**, which re-checks the finished tile grid
  independently of the generator's own checks (see `docs/ARCHITECTURE.md`). "Passes every hard
  rule" means zero hard violations: room counts, rectangular rooms, living room on the edge,
  one connected corridor, corridor at most 24%, staircase touches corridor only, uniform and
  flush bathrooms, contact rules, reachability, and (for buildings) staircase alignment and
  total counts.
* **Trials**: 40 per configuration for A; 60 for C and E (seeds); 24 for D; 30 for B and the version comparison.
  Success rates carry 95% Wilson intervals; with 30 trials an observed 100% still allows a true
  rate as low as about 89% (91% with 40, 94% with 60).
* **Time**: A and D are timed single-process. B, C, E and the version comparison run through the
  pipeline experiments' worker processes, so their times are only comparable within a table. All
  requests in B are in the prebuilt grid cache, so the "first-request grid search" column is 0; the
  one-off search for a request outside the cache is bounded in the app (20 s) and is not part of these tables.
* **Limits of this evidence**: one machine, one tileset, one author writing both the rules
  and the checker (the code is independent, the intent is not), and modest trial counts.
  Over the whole supported request space (not just these seven requests) see `results/FULL_SPACE.md`.

### A. Standard WFC vs N-WFC

**Layer-2 room compatibility off**

| grid | generator | success | time s (mean ± sd) | p95 s | contradictions | peak MiB | structurally valid | reachable |
|---|---|---|---|---|---|---|---|---|
| 7x7 | WFC | 100% (91%-100%) | 0.039 ± 0.002 | 0.041 | 0.00 | 0.7 | 100% | 60% |
| 7x7 | NWFC | 100% (91%-100%) | 0.056 ± 0.003 | 0.060 | 0.00 | 5.6 | 100% | 55% |
| 10x10 | WFC | 100% (91%-100%) | 0.092 ± 0.005 | 0.096 | 0.00 | 1.3 | 100% | 55% |
| 10x10 | NWFC | 100% (91%-100%) | 0.120 ± 0.002 | 0.123 | 0.00 | 5.6 | 100% | 42% |
| 13x13 | WFC | 100% (91%-100%) | 0.169 ± 0.002 | 0.172 | 0.00 | 1.8 | 100% | 35% |
| 13x13 | NWFC | 100% (91%-100%) | 0.211 ± 0.001 | 0.213 | 0.00 | 5.6 | 100% | 38% |
| 16x16 | WFC | 100% (91%-100%) | 0.270 ± 0.002 | 0.274 | 0.00 | 2.4 | 100% | 30% |
| 16x16 | NWFC | 100% (91%-100%) | 0.326 ± 0.002 | 0.330 | 0.00 | 5.6 | 100% | 42% |
| 19x19 | WFC | 100% (91%-100%) | 0.397 ± 0.003 | 0.401 | 0.00 | 2.7 | 100% | 18% |
| 19x19 | NWFC | 100% (91%-100%) | 0.468 ± 0.003 | 0.473 | 0.00 | 5.6 | 100% | 18% |
| 25x25 | WFC | 100% (91%-100%) | 0.729 ± 0.004 | 0.737 | 0.00 | 3.7 | 100% | 10% |
| 25x25 | NWFC | 100% (91%-100%) | 0.831 ± 0.003 | 0.835 | 0.00 | 5.6 | 100% | 8% |
| 31x31 | WFC | 100% (91%-100%) | 1.163 ± 0.005 | 1.173 | 0.00 | 4.6 | 100% | 2% |
| 31x31 | NWFC | 100% (91%-100%) | 1.288 ± 0.003 | 1.292 | 0.00 | 5.6 | 100% | 2% |
| 37x37 | WFC | 100% (91%-100%) | 1.719 ± 0.008 | 1.730 | 0.00 | 5.4 | 100% | 2% |
| 37x37 | NWFC | 100% (91%-100%) | 1.860 ± 0.008 | 1.872 | 0.00 | 5.6 | 100% | 2% |
| 46x46 | WFC | 100% (91%-100%) | 2.796 ± 0.011 | 2.812 | 0.00 | 7.2 | 100% | 0% |
| 46x46 | NWFC | 100% (91%-100%) | 2.891 ± 0.007 | 2.902 | 0.00 | 5.6 | 100% | 0% |

**Layer-2 room compatibility on**

| grid | generator | success | time s (mean ± sd) | p95 s | contradictions | peak MiB | structurally valid | reachable |
|---|---|---|---|---|---|---|---|---|
| 7x7 | WFC | 100% (91%-100%) | 0.164 ± 0.007 | 0.175 | 0.00 | 0.3 | 100% | 82% |
| 7x7 | NWFC | 100% (91%-100%) | 0.159 ± 0.004 | 0.166 | 0.00 | 5.2 | 100% | 65% |
| 10x10 | WFC | 100% (91%-100%) | 0.403 ± 0.011 | 0.420 | 0.00 | 0.8 | 100% | 68% |
| 10x10 | NWFC | 100% (91%-100%) | 0.366 ± 0.007 | 0.379 | 0.00 | 5.2 | 100% | 45% |
| 13x13 | WFC | 100% (91%-100%) | 0.751 ± 0.017 | 0.771 | 0.00 | 1.1 | 100% | 55% |
| 13x13 | NWFC | 100% (91%-100%) | 0.661 ± 0.009 | 0.673 | 0.00 | 5.2 | 100% | 50% |
| 16x16 | WFC | 100% (91%-100%) | 1.198 ± 0.022 | 1.232 | 0.00 | 1.8 | 100% | 38% |
| 16x16 | NWFC | 100% (91%-100%) | 1.039 ± 0.014 | 1.061 | 0.00 | 5.2 | 100% | 32% |
| 19x19 | WFC | 100% (91%-100%) | 1.750 ± 0.021 | 1.781 | 0.00 | 2.0 | 100% | 25% |
| 19x19 | NWFC | 100% (91%-100%) | 1.500 ± 0.014 | 1.521 | 0.00 | 5.2 | 100% | 25% |
| 25x25 | WFC | 100% (91%-100%) | 3.184 ± 0.037 | 3.231 | 0.00 | 3.0 | 100% | 10% |
| 25x25 | NWFC | 100% (91%-100%) | 2.689 ± 0.019 | 2.718 | 0.00 | 5.2 | 100% | 15% |
| 31x31 | WFC | 100% (91%-100%) | 5.051 ± 0.052 | 5.150 | 0.00 | 3.7 | 100% | 15% |
| 31x31 | NWFC | 100% (91%-100%) | 4.228 ± 0.035 | 4.280 | 0.00 | 5.2 | 100% | 8% |
| 37x37 | WFC | 100% (91%-100%) | 7.351 ± 0.062 | 7.449 | 0.00 | 4.5 | 100% | 5% |
| 37x37 | NWFC | 100% (91%-100%) | 6.091 ± 0.039 | 6.156 | 0.00 | 5.2 | 100% | 2% |
| 46x46 | WFC | 100% (91%-100%) | 11.659 ± 0.090 | 11.778 | 0.00 | 6.1 | 100% | 2% |
| 46x46 | NWFC | 100% (91%-100%) | 9.533 ± 0.042 | 9.610 | 0.00 | 5.2 | 100% | 0% |

**What A shows.** Neither algorithm ever hit a contradiction, at any size, with or without
Layer-2 compatibility, so there was no restart for nesting to save: both succeed in 100% of
trials. With edge matching only, N-WFC is slower than baseline WFC by 1.44x at 7x7, 1.18x at 19x19 and
1.03x (near parity) at 46x46: the ratio falls steadily with size (mean 1.19x over the nine sizes). With Layer 2
on, N-WFC is slightly faster already at 7x7 (0.97x) and **faster at every size from 10x10 up** (0.91x down to 0.82x, i.e. 9% to 18%
less time; 9.5 s against 11.7 s at 46x46). Memory is bounded: about 5.2 to 5.6 MiB at every size,
against baseline growing from 0.3 to 7.2 MiB, crossing over around 40x40 cells. So the base paper's speed
advantage appears here only at large sizes with Layer 2 on, and as near parity with edge matching only; the
clearest advantage is bounded memory and, from experiment D, the ability to stay inside subcomplete
tilesets. Separately, the raw tile outputs are poor floor plans: with edge matching only, the share of
layouts in which every room is reachable from an entrance is 55% to 60% at 7x7 and 0% to 2% from 31x31
upward. That is why the macro planner and repair stages exist.

### B. Full pipeline scalability

| request | floors | success | passes every hard rule | time s (mean ± sd) | p95 s | first-request grid search s | corridor max (mean) | quality /100 | tile grid |
|---|---|---|---|---|---|---|---|---|---|
| small 1f | 1 | 100% (89%-100%) | 100% | 1.0 ± 0.0 | 1.1 | 0.0 | 21% | 97 | 25x28 |
| medium 1f | 1 | 100% (89%-100%) | 100% | 1.4 ± 0.0 | 1.4 | 0.0 | 21% | 97 | 28x31 |
| large 1f | 1 | 100% (89%-100%) | 100% | 1.8 ± 0.0 | 1.8 | 0.0 | 17% | 98 | 34x40 |
| medium 2f | 2 | 100% (89%-100%) | 100% | 6.6 ± 2.9 | 13.5 | 0.0 | 22% | 93 | 34x25 |
| large 2f | 2 | 100% (89%-100%) | 100% | 7.7 ± 2.8 | 12.6 | 0.0 | 21% | 97 | 34x34 |
| dense 2f | 2 | 100% (89%-100%) | 100% | 3.6 ± 0.5 | 4.1 | 0.0 | 23% | 96 | 37x37 |
| large 3f | 3 | 100% (89%-100%) | 100% | 11.9 ± 7.3 | 25.6 | 0.0 | 23% | 94 | 34x25 |

**What B shows.** Generation takes 1.0 to 1.8 s per one-floor building and 3.6 to 11.9 s per two- or
three-floor building (mean; p95 up to 25.6 s), with no generation failure and **every building passing every
hard rule** in all seven requests (30 trials each), including the dense 2-floor mix that failed 20% of
buildings in the 18 Oct run. The mean quality score (scale of `score_quality`) is 93 to 98, against 72 to 78 then. The
corridor share stays at or below the 24% cap in the mean of the per-building maximum (17% to 23%), so the cap
is still tight on dense requests. Times are higher than on 18 Oct (0.6 to 6 s) because the generator now does
more work to meet the layout rules.

### C. Constraint levels

| request | level | success | exact room counts | passes every hard rule | hard violations / plan | time s |
|---|---|---|---|---|---|---|
| medium 1f | L0 tiles only | 100% (94%-100%) | 0% | 0% | 276.6 | 0.85 |
| medium 1f | L1 + room compatibility | 100% (94%-100%) | 0% | 0% | 344.6 | 2.67 |
| medium 1f | L2 exact counts | 100% (94%-100%) | 100% | 0% | 1.0 | 1.58 |
| medium 1f | L3 all layout rules | 100% (94%-100%) | 100% | 100% | 0.0 | 1.42 |
| medium 2f | L2 exact counts | 100% (94%-100%) | 100% | 0% | 5.7 | 5.46 |
| medium 2f | L3 all layout rules | 100% (94%-100%) | 100% | 100% | 0.0 | 7.56 |

**What C shows.** Each level buys something specific. Tile rules alone (L0, L1) produce
structurally valid grids with the wrong rooms (hundreds of rule violations per plan). Exact room
counts (L2, rule layer off) get the counts right in every trial but still break about 1 (1 floor) to 6 (2 floors; 5.7) hard
rules per plan. Only the full rule layer (L3) produces plans that pass every check, at a modest
cost in time: 1.4 s against 1.6 s for L2 on the 1-floor request (L3 is not slower) and 7.6 s against 5.5 s (1.4x) on the 2-floor request.

### D. Tileset size (19x19, layer 1)

| tileset | tiles | generator | success (95% CI) | time s | contradictions |
|---|---|---|---|---|---|
| core 100% (1968) | 1968 | WFC | 100% (86%-100%) | 0.401 | 0.00 |
| core 100% (1968) | 1968 | NWFC | 100% (86%-100%) | 0.475 | 0.00 |
| core 50% | 984 | WFC | 100% (86%-100%) | 0.195 | 0.00 |
| core 50% | 984 | NWFC | 100% (86%-100%) | 0.226 | 0.00 |
| core 25% | 492 | WFC | 100% (86%-100%) | 0.103 | 0.00 |
| core 25% | 492 | NWFC | 100% (86%-100%) | 0.117 | 0.00 |
| core 10% | 196 | WFC | 100% (86%-100%) | 0.053 | 0.00 |
| core 10% | 196 | NWFC | 100% (86%-100%) | 0.053 | 0.04 |
| core 5% | 98 | WFC | 100% (86%-100%) | 0.045 | 0.29 |
| core 5% | 98 | NWFC | 88% (69%-96%) | 0.035 | 0.14 |
| curated 16, not subcomplete | 16 | WFC | 100% (86%-100%) | 0.017 | 0.00 |
| curated 16, not subcomplete | 16 | NWFC | 0% (0%-14%) | n/a | n/a |

**What D shows.** Both generators are robust down to 10% of the tiles. At 5% of the tiles
N-WFC fails in 12% of trials (3 of 24; baseline 0%), and on the curated 16-tile set that lacks
subcompleteness N-WFC fails in **every** trial while baseline WFC succeeds. The recorded
contradiction history makes the cause concrete: every one of those failures is a subgrid that was
already contradictory before it made a single choice (inherited edges no tile can satisfy), the
exact failure the base paper's subcompleteness condition exists to rule out.

### E. Seeds: reproducibility and diversity

| request | seeds | same seed gives same layout | distinct layouts | distinct up to mirroring | mean layout distance |
|---|---|---|---|---|---|
| small 1f | 60 | 100% | 60% | 37% | 0.672 |
| medium 1f | 60 | 100% | 60% | 38% | 0.690 |
| large 1f | 60 | 100% | 23% | 15% | 0.269 |
| medium 2f | 60 | 100% | 62% | 62% | 0.638 |
| raw N-WFC 25x25 | 60 | 100% | 100% | 100% | 0.755 |

**What E shows.** Reproducibility is exact: the same seed gave the same layout in every case (60 of 60).
Across 60 seeds, 23% to 62% of the layouts are distinct, and counting a layout and its mirror image as one,
15% (large 1 floor), 37% (small 1 floor), 38% (medium 1 floor) and 62% (medium 2 floors). (With 20 seeds the
share was higher, 45% to 90%: a finite set of layouts repeats more as more seeds are drawn, which is why the app
checks each new layout against a record and never shows one twice.) The large one-floor
request is the weakest (mean layout distance 0.27): its rules leave few valid arrangements. Raw N-WFC, with no
layout rules, is 100% distinct, so diversity and rule compliance trade off directly. (The first version of this
experiment gave only 15 to 20% distinct layouts; random mirroring, shuffled suite order and a random choice among
acceptable plans raised it.) A separate measurement with 60 fixed seeds (logbook 13.41) found that a small
request has only a handful of layouts that differ by 10% or more (1 floor 3/3/1: 5; 2 floors 5/5/1/2: 27).

### Same requests, three versions of the generator

| request | version | success | passes every hard rule | hard violations / building | corridor max (mean) | time s |
|---|---|---|---|---|---|---|
| small 1f | shipped (main) | 100% (89%-100%) | 0% | 6.1 | 19% | 0.2 |
| small 1f | candidate checkpoint | 100% (89%-100%) | 0% | 6.5 | 28% | 0.3 |
| small 1f | current | 100% (89%-100%) | 100% | 0.0 | 21% | 0.9 |
| medium 1f | shipped (main) | 100% (89%-100%) | 0% | 8.5 | 22% | 0.4 |
| medium 1f | candidate checkpoint | 100% (89%-100%) | 0% | 7.8 | 24% | 0.5 |
| medium 1f | current | 100% (89%-100%) | 100% | 0.0 | 21% | 1.2 |
| large 1f | shipped (main) | 100% (89%-100%) | 0% | 11.6 | 16% | 0.4 |
| large 1f | candidate checkpoint | 100% (89%-100%) | 0% | 10.8 | 14% | 0.5 |
| large 1f | current | 100% (89%-100%) | 100% | 0.0 | 17% | 1.5 |
| medium 2f | shipped (main) | 100% (89%-100%) | 0% | 15.1 | 28% | 9.5 |
| medium 2f | candidate checkpoint | 100% (89%-100%) | 0% | 15.4 | 30% | 3.5 |
| medium 2f | current | 100% (89%-100%) | 100% | 0.0 | 22% | 5.5 |
| large 2f | shipped (main) | 63% (46%-78%) | 0% | 18.9 | 32% | 16.0 |
| large 2f | candidate checkpoint | 100% (89%-100%) | 0% | 20.3 | 18% | 2.0 |
| large 2f | current | 100% (89%-100%) | 100% | 0.0 | 21% | 6.3 |

**What the version comparison shows.** The same requests, three generators, one checker. The
shipped code (`main`) produced layouts that pass every hard rule in **0%** of buildings, with 6.1
to 18.9 hard violations per building, and failed outright in 37% of the large 2-floor trials (19 of 30 succeeded). The
candidate checkpoint (the first commit on this branch) was no better on rules (0%), though
faster on the 2-floor requests. The current code passes in 100% of buildings on every request,
in 0.9 to 6.3 s: faster than the shipped code on the 2-floor requests (5.5 s against 9.5 s and 6.3 s against 16.0 s)
and slower on the 1-floor ones (0.9 to 1.5 s against 0.2 to 0.4 s).

## Known weaknesses these experiments expose

1. **The corridor cap is tight on dense requests**: the mean of the per-building maximum corridor share is
   up to 23% against the 24% cap, though every building passed.
2. **Layout diversity is limited by the rules and the fixed room sizes**, as above; a small request used
   many times runs out of layouts that differ visibly.
3. **First-request latency** for a request outside the prebuilt cache (cache: 936 requests, 844 of them supported; see `results/FULL_SPACE.md`): the
   app bounds the one-off grid search to 20 s; the library can take up to 120 s.
4. **N-WFC is not clearly faster than baseline WFC on this tileset**: near parity (1.03x) with edge matching only at 46x46, up to 18%
   faster with Layer 2 on; its clear advantage is bounded memory.

## Reproduce

```bash
pip install -r requirements-dev.txt
python experiments/benchmarks.py all            # ~50 min at --scale 1; add --quick for a smoke run
                                                # (tables here: a, d at --scale 2; b, c, e, versions at --scale 3, about 2.5 h)
python experiments/make_report.py --write       # tables -> results/TABLES.md
python experiments/make_animation.py            # GIFs -> docs/media
```

Experiment A and D do not depend on the planner; B, C, E and the version comparison do. The
version comparison checks out the two older commits into temporary git worktrees, so it needs a
full clone.
