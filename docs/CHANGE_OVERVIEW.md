# Change Overview

An overview of what changed in the N-WFC floor-plan generator, grouped by theme, with **line references into `PROJECT_LOGBOOK.md`** (written `Logbook L<n>`; line numbers are for the file as written on 21 Oct 2026, so re-check them if the logbook is edited). No code is included. Times are IST. Fine-grained detail is in `CODE_CHANGE_LOG.md`.

**Reliability of sources:** everything before 17 Oct comes from the original project log (no code history, unverified). From 17 Oct it comes from git commits.

---

## 1. Where to start (for a fresh session)

1. Read `PROJECT_LOGBOOK.md` sections 9b and 10 (Logbook L314–L326) for source caveats and open work, and Phase 15 (Logbook L204–L211) for the current problem.
2. Read `docs/HANDOFF.md` for the grid-search slowness investigation and the ordered plan.
3. Check whether the prebuild finished: `python experiments/prebuild_grids.py --check` (expect "0 requests to build" when done).
4. Run tests with `../venv/bin/python -m pytest -m "not slow" -q` (about 4 min). Last result: 223 passed, 2 skipped, 1 failed (the prebuilt-grid coverage test, which fails only while the cache is incomplete).

## 2. Changes by theme

### 2.1 Solver (baseline WFC and N-WFC)
* Baseline WFC built; N-WFC built with chronological backtracking inside subgrids and outward ("exterior") backtracking. Tileset grown from 16 to 58 tiles to be subcomplete; later larger sets (345, 710, 1,968 tiles). *Logbook L61–L71, L92–L102.*
* Entrance expressed as a property of wall edges, not a special edge code. *Logbook L67.*
* Shared boundary lines and corners now go to the higher-priority room type, so room sizes no longer depend on solve order; bathrooms win over bedrooms; bedrooms win mixed corners. *Logbook L184–L185, L187.*
* Door look-ahead (drop door tiles a neighbouring subgrid's room cannot accept): made floor-2 tile solving go from 0/14 to 14/14; origin of the change was never recorded. *Logbook L168, L309.*
* Contradictions are now recorded (where, why, backtracks, recovered or not); generation traces and animated GIFs added. *Logbook L191–L192.*

### 2.2 Constraints and validation
* Two-layer constraint design (geometric edges, then room-type compatibility). *Logbook L42–L58.*
* Walls, doors and corridor rules tightened over Aug–Sep (no cross-room corridor/open edges, doors only room-to-corridor, kitchen/living open, bathroom beside bedroom). *Logbook L92–L112.*
* 17 Oct: independent validator and FloorPlan model added; it checks every layout rule on the finished plan, scores 0–100, and found a real defect on first use. *Logbook L187.*
* 21 Oct: new hard rule that the living room is at least 10% of a floor. *Logbook L206.*

### 2.3 Macro planner (zoning)
* Zoning introduced to give plans global structure. *Logbook L73–L78.*
* Reserved-slot placement for dense requests (bedroom+bathroom suites) turned 6 bed + 7 bath from 0–25% reliable into 6/6 in about 2 s. *Logbook L121–L138.*
* Candidate planner (scoring, best-of-N, kitchen corner with corridor ring, feasibility sizing) applied to the source on 17 Oct. *Logbook L159–L165, L174, L181.*
* Layout acceptance rules from 17–19 Oct: living room a rectangle on the edge; one connected corridor; stairs touch corridor only; bathrooms touch only bedrooms/bathrooms/corridor; kitchen touches no bedroom, bathroom or living room; bedrooms never touch living room; all rooms single rectangles; counts exact. *Logbook L182–L184, L198–L202.*
* Room-share rules: corridor capped (about 24% accepted), kitchen ≤ 20%, bedrooms ≥ 25%, bedroom proportions 1.25–1.5, living minimum 12% in planning. *Logbook L185, L189, L200–L201, L206.*
* Ground-floor entrance placed on the living room; bathrooms preferred on the building edge. *Logbook L202.*

### 2.4 Sizing
* Several rewrites (Sep) to reach corridor and bedroom targets; two root causes found: sizes tuned for a smaller grid than the shared one, and a living-room cap present in only one of two sizing functions. *Logbook L139–L158.*
* Reversed or abandoned: ground-floor-only kitchen/living, bathroom stacking, balcony-dominance rewrite, kitchen-before-bedrooms ordering. *Logbook L149–L158, L292–L295.*

### 2.5 Grid search and caching (the current focus)
* One shared grid is chosen for all floors; results cached in memory, `grid_cache.json` and the shipped `grid_cache_prebuilt.json`. *Logbook L185, L199.*
* 18 Oct: made deterministic (two cold runs had given different grids); thread-join bug found (125 s vs 24 s). *Logbook L195.*
* 21 Oct: widened window for crowded floors; cache version bumped; prebuild extended to 936 requests; live search capped at 120 s; unsupported requests rejected early. *Logbook L206, L210.*
* Cache status: 419 of 936 requests had a current-version entry when checked; prebuild running. *Logbook L209, L211.*

### 2.6 Multi-floor
* Counts split across floors with one living room per floor, balconies on upper floors only. Same staircase position on every floor. *Logbook L97–L98, L231.*
* 19–21 Oct: building regenerated when an upper floor cannot use the staircase or a hard rule breaks (up to 6 attempts or 45 s); crowded floors levelled; app stops repeat-avoidance retries after about 20 s. *Logbook L201, L206–L207.*

### 2.7 Application, API and service
* Streamlit app (28 Aug), PDF export, retry and area breakdown; repeated-layout avoidance. *Logbook L95, L103–L112.*
* 18 Oct: parallel ranked generation service, REST API with request validation, container image. *Logbook L190.*
* 21 Oct: limits of 8 bedrooms, 8 bathrooms, 2 kitchens, 3 balconies and at most 2 bathrooms per bedroom enforced in the API, the app, and the generation entry point. *Logbook L206, L210.*

### 2.8 Benchmarks, tests, CI, docs
* E1–E5 experiments run on 25 Aug (pre-zoning code) — reachability 0% everywhere; a re-run is pending. *Logbook L79–L85.*
* 18 Oct: benchmark suite with report; reproducibility tests; CI; real requirements; README and architecture doc. *Logbook L186–L196.*
* 21 Oct: stale tests replaced; new tests for living minimum, crowded-floor levelling, rebuild-on-hard-violation and the supported-range check. *Logbook L206, `CODE_CHANGE_LOG.md` entry for commit 9cd73fe.*

### 2.9 Data and learned scorer
* ResPlan (17,000 plans) used to train a small scorer (98.9% on adjacency plausibility); it is on by default in the app but has never been tested on versus off. *Logbook L86–L91, L170.*

## 3. Measured behaviour changes

| Area | Before | After | Reference |
|---|---|---|---|
| 6 bed + 7 bath generation | 0–25% success, 20–40 s | 6/6 in 1.2–2.0 s | Logbook L131–L138 |
| Real-app corridor share | 60.5% | 8.5–15.3% | Logbook L144 |
| Living room (upper floors) | over 50% | 23.7–31.6% | Logbook L156 |
| Floor-2 tile solve | 0/14 | 14/14 | Logbook L168 |
| Kitchen touching bedroom/bathroom | 17/20 plans | 0/20 | Logbook L161–L163 |
| Layout diversity | 3–4 distinct per 20 seeds | 58–75% distinct | Logbook L188, L194, L311 |
| Plans passing every hard rule | shipped code 0% | current code 100% (80% large 2-floor) | Logbook L196, L310 |
| 5 bed/5 bath/2 balcony/2 floors | 91 s (first request) | 4.5–11 s when the grid is cached | Logbook L209 |

## 4. Known gaps and risks

* Prebuild incomplete (see 2.5); first requests outside the cache can still be slow, now bounded at 120 s.
* A building attempt can run past the 45 s budget; the check happens only between attempts. *Logbook L206, L324.*
* Not built: one door per room, a single thin corridor network across floors, the "schematic only" disclaimer. *Logbook L326.*
* The learned scorer and the E1–E5 experiments still reflect an earlier system. *Logbook L170, L325.*
* Origin of the door look-ahead change is unknown. *Logbook L316.*
* Dataset licence resolved: data CC BY 4.0, code MIT (ResPlan README). *Logbook L318.*
* Sandbox resets previously lost work; commit often. *Logbook L21.*
