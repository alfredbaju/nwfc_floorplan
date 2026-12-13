# Change Overview

An overview of what changed in the N-WFC floor-plan generator, grouped by theme, with **line references into `PROJECT_LOGBOOK.md`** (written `Logbook L<n>`; line numbers are for the file as written on 21 Oct 2026 and stay valid because the logbook is only appended to; sections 12 and 13 (21–24 Oct) are cited by section name, so re-check them if the logbook is edited). No code is included. Times are IST. Fine-grained detail is in `CODE_CHANGE_LOG.md`.

**Reliability of sources:** everything before 17 Oct comes from the original project log (no code history, unverified). From 17 Oct it comes from git commits.

---

## 1. Where to start (for a fresh session)

1. Read `docs/HANDOFF.md` first: standing user rules, current state (section 3m is the end-of-session status of 13 Dec: what failed, what needs rework, what is pending, what the user must supply), what was resolved on 23 Oct and the ordered pending work. The October (Phase 1) documents are frozen; the current ones are under `phase2/` (`docs/PHASES.md`).
2. Then `PROJECT_LOGBOOK.md` section 13 (23–26 Oct; the 26-27 Oct entries 13.26–13.34 cover the title change, the N-WFC slowdown finding, app fixes, the final-review deck, the explainer PDF and the video brief) and section 12 (21 Oct evening), sections 9b and 10 (Logbook L314–L326) for source caveats, and Phase 15 (Logbook L204–L211) for the grid-search history. Sections 12 and 13 supersede the Phase 15 status lines.
3. Check cache state: `python experiments/prebuild_grids.py --check` (expect "0 requests to build"; it was 0 on 21 Oct).
4. Run tests with `../venv/bin/python -m pytest -m "not slow" -q` (about 4 min). Last full-suite result (13 Dec, final code): 386 passed, 2 skipped, 0 failed (12 min 22 s). Use `../venv315/bin/python`.
5. The report and project diary are in `report/` and the research paper draft in `paper/` (both uncommitted). Do not commit them until the user agrees; commit code only when every test and run is clean.
6. Pending work is ranked in `PROJECT_LOGBOOK.md` section 13.5 and `HANDOFF.md` section 5 (top: decisions D1-D6, then re-run E1-E5/benchmarks, update every document with the final numbers, close the paper's placeholders; see logbook 13.35 "Left to do" and 13.38).
7. Keep the four log files current as work happens (standing rule): append to the logbook, refresh HANDOFF, add a CUSTOM entry to `docs/tools/make_code_change_log.py` and re-run it, then fix this overview.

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
* Cache status: complete, 936 of 936 requests (21 Oct evening); 261 of them are fallback grids. A full check on 23 Oct found 50 with hard-rule violations (49 with two kitchens); those 50 mixes are now refused, leaving 886 supported requests. *Logbook L209, L211, sections 12 and 13.*

### 2.6 Multi-floor
* Counts split across floors with one living room per floor, balconies on upper floors only. Same staircase position on every floor. *Logbook L97–L98, L231.*
* 19–21 Oct: building regenerated when an upper floor cannot use the staircase or a hard rule breaks (up to 6 attempts or 45 s); crowded floors levelled; app stops repeat-avoidance retries after about 20 s. *Logbook L201, L206–L207.*

### 2.7 Application, API and service
* Streamlit app (28 Aug), PDF export, retry and area breakdown; repeated-layout avoidance. *Logbook L95, L103–L112.*
* 18 Oct: parallel ranked generation service, REST API with request validation, container image. *Logbook L190.*
* 23 Oct: the 50 failing mixes are refused by the generator, the API (422) and the app (`data/unsupported_requests.json`); a "schematic concept only" notice is drawn on every plan, shown in the app and returned by the API. *Logbook section 13.*
* 21 Oct: limits of 8 bedrooms, 8 bathrooms, 2 kitchens, 3 balconies and at most 2 bathrooms per bedroom enforced in the API, the app, and the generation entry point. *Logbook L206, L210.*

### 2.8 Benchmarks, tests, CI, docs
* E1–E5 experiments run on 25 Aug (pre-zoning code) — reachability 0% everywhere; a re-run is pending. *Logbook L79–L85.*
* 18 Oct: benchmark suite with report; reproducibility tests; CI; real requirements; README and architecture doc. *Logbook L186–L196.*
* 23 Oct: E1–E5 re-run on the current pipeline and a learned-scorer on/off test added (`experiments/scorer_ablation.py`); slow suite run for the first time (34 passed). *Logbook section 13.*
* 21 Oct: stale tests replaced; new tests for living minimum, crowded-floor levelling, rebuild-on-hard-violation and the supported-range check. *Logbook L206, `CODE_CHANGE_LOG.md` entry for commit 9cd73fe.*

### 2.9 Data and learned scorer
* ResPlan (17,000 plans) used to train a small scorer (98.9% on adjacency plausibility); it is on by default in the app. Tested on versus off on 23 Oct: identical layouts in all 80 pairs, so it has no effect and only adds 1.5–2.3× time. *Logbook L86–L91, L170, section 13.*

### 2.10 Written deliverables, presentation and app changes (25–26 Oct, uncommitted)
* Project title changed to "Generalizing Nested Wave Function Collapse to Structurally-Constrained Architectural Floor-Plan Generation" in the report and diary; certificate page re-spaced to one page. *Logbook section 13.26.*
* Cause of the "N-WFC about 2x slower" result found by profiling: `_weighted_shuffle` (`src/nwfc.py`) ranks every candidate tile up front. **Fixed 8 Dec** with a lazy draw: N-WFC is now at parity with WFC at 46x46 with Layer 2 off (was about 2x slower) and 5-14% faster from 10x10 up with Layer 2 on. Documents still quote the old result; list in *Logbook section 13.35*.
* `app.py`: download buttons keep the plans, history for all runs, independent rule check, refused mixes disabled up front, time estimate, retry of another seed after a failed Random-seed run; `src/multi_floor.py` error message corrected. *Logbook sections 13.29, 13.30.*
* Final-review deck restructured to the required outline (introduction, problem definition, literature survey, proposed system, results, hardware and software, applications, advantages, conclusion, references, publication details); PDF export; detailed explainer PDF (43 pages); Gemini video prompt. *Logbook sections 13.28, 13.31, 13.32, 13.33.*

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
| Fallback-grid requests passing every hard rule (seed 1) | 9 of 14 sampled | 211 of 261 (50 now refused) | Logbook section 13 |
| Learned scorer on vs off | never tested | identical layouts in 80 of 80 pairs | Logbook section 13 |

* 8 Dec: N-WFC tile ordering made lazy, E1-E5/benchmarks/scorer test re-run, 262 tests pass, cache still valid, environment moved to Python 3.15.2 (`../venv315`), app and API smoke-tested, reworded survey copy made (uncommitted). *Logbook section 13.35.*

* 8 Dec: list of inputs and decisions needed from the user recorded (logbook 13.36; HANDOFF section 3d).

* 8 Dec (later): best-of-N in the app, one doorway per room (`src/door_trim.py`), corridor alignment between floors; refused mixes confirmed structurally infeasible; 269 tests pass (uncommitted). *Logbook section 13.37.*

* 8 Dec (end of session): work left, ideas and decisions to take recorded (logbook 13.38; HANDOFF section 3f). No code changed. *Logbook section 13.38.*

* 12 Dec: five colour themes for the app (three dark, two light; dark default; Sanzo Wada palettes), a theme picker, themed tables and figures (`src/themes.py`, `app.py`, `src/visualize.py`); 24 new tests, fast suite 256 passed (uncommitted). *Logbook section 13.39.*

* 12 Dec (later): the app keeps its plan when any widget changes, SVG and JSON export, nearest-supported-mix buttons for refused requests, a side-by-side compare view for best-of-N, share codes and `?code=` links, room areas on the plan, and a reproducibility seed table for every report/paper building figure (`app.py`, `src/sharecode.py`, `src/suggest.py`, `src/exports.py`, `experiments/reproducibility_table.py`, `docs/REPRODUCIBILITY.md`); Full suite (fast and slow) 339 passed, 2 skipped on 12 Dec (the run began before one assertion in `tests/test_suggest.py` was tightened to all 50 refused mixes; that file was re-run and passes) (uncommitted). *Logbook section 13.40.*

* 12 Dec (later still): generation always finishes within 60 s (parallel worker pool, hard deadline, bounded grid search, downloads built on click) and random layouts are never repeated (a record of shown layouts, kept between runs); API gets a 55 s limit (`src/timed_generation.py`, `src/single_floor.py`, `app.py`, `src/api.py`, `src/service.py`); Full suite (fast and slow) 359 passed, 2 skipped on 12 Dec (uncommitted). *Logbook section 13.41.*
* 12 Dec (later again): room labels now sit on a cell of their own room, so a bent corridor is no longer labelled over the living room (`src/visualize.py`); more layout variety by searching more macro plans was tried and gave none, so it was removed (variable room sizes left as future work). *Logbook section 13.42.*
* 12 Dec (last): benchmarks and scorer test re-run on the current code; `docs/BENCHMARKS.md`, README, paper and report brought up to the new numbers (N-WFC is no longer 'about 2x slower': ratio 1.42 falling to 1.00 with edge matching only, faster with Layer 2 on at 10x10 and above; all seven pipeline requests pass every hard rule). The deck, guide, Gemini brief, explainer, survey and diary still carry the October numbers. *Logbook section 13.43.*

* 13 Dec: working software, performance and research evaluation completed against the supported scope. New: `src/killable_pool.py` (the API stops a task past its deadline and shares workers between requests), a real-browser check and a live API check (17 checks each, both pass), a whole-space sweep over every supported request (`experiments/full_space_sweep.py`, `results/FULL_SPACE.md`) that found 42 more mixes to refuse (92 refused, 844 supported; two full passes returned a rule-passing layout for all 844, mean 8 s, slowest 43.5 s), larger trial counts for every benchmark (A 40, B 30, C 60, D 24, E 60, versions 30, scorer 60 seeds), `docs/FUTURE_WORK.md` (F1 to F20, referenced and not implemented). Fixed: the novelty value of a shown layout. Documents (BENCHMARKS, README) brought up to the new numbers; the new paper and report are Phase 2 copies under `phase2/` while the October documents stay as Phase 1 (`docs/PHASES.md`). Fast and slow suite: 368 passed, 2 skipped. *Logbook section 13.44.*
* 13 Dec (later): everything except the paper and the reports completed (logbook 13.46). Scope closed: every building needs a bedroom, a bathroom and a kitchen; a one-floor house may have 1 to 4 living rooms; 1,143 requests supported (844 + 299 one-floor living-room requests, each passed in two full passes), 99 refusal entries. The pool serves the least-used request first and preempts a hogging task; the API answers 409 (never a repeat) when a small request has run out of new layouts; the app no longer freezes when 2 or more living rooms are chosen (a grid search ran on the page thread). Pre-November files restored to October (`README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md`, `results/`); Phase 2 versions in `phase2/docs/` and `phase2/results/`; full data pack (E1 to E5, API latency, resource use, failure breakdown, environment, code and test counts, whole-space sweeps) and `phase2/screenshots/`. Paper, report and the Phase 2 deck, guide, brief, explainer, survey update and diary wait for the final stage and the user's data. *Logbook section 13.46.*
* 13 Dec (end of session): the session is wrapped up in one place (logbook 13.47, HANDOFF 3m): topics discussed (themes, ideas 1-7, the 60 s limit, paper questions, completion estimates, Phase split, limits), current status, 18 failed or problem tasks with their resolution, the rework list for the final stage, pending work and the data and decisions needed from the user. No code changed. *Logbook section 13.47.*

## 4. Known gaps and risks

* **FIXED 25 Oct (uncommitted): random generation now uses macro-zoning.** Random mode draws a supported request from the seed and uses the planner (`app.py`, `draw_random_request`). Report Chapter 3 and Appendix B not yet updated. *Logbook section 13.23.*

* 99 refusal entries (50 two-kitchen mixes with few bedrooms found on 23 Oct, 42 found by the 13 Dec whole-space sweep: few rooms over 2-3 floors, a few very heavy mixes; 7 one-floor living-room mixes); 1,143 requests are supported (844 with one living room per floor and 299 one-floor requests with 2 to 4) and each passed two full passes through the app's path. The refusal list rests on one to three runs per request, so it is approximate. There is no longer a zone outside the cache: the app, the API and share codes refuse it.
* A first building attempt can still run past the 45 s budget (about 40–57 s on the slowest supported mixes); retries are now bounded by a deadline, and a harder cap was tried and rejected because it broke hard rules. *Logbook L206, L324, section 13.*
* Built 8 Dec: one doorway per room, corridor alignment between floors (logbook 13.37). Not built: a single thin corridor network across floors, variable room sizes, 4 floors, multiple living rooms, ground-floor balconies, non-rectangular footprints (decisions in logbook 13.38). *Logbook L326.* (The "schematic only" disclaimer was built on 23 Oct.)
* E1–E5 and the scorer test were re-run on the current system on 23 Oct; trial counts and seeds are still small, and E-script docstrings still say "90 tiles" (the set has 1,968). *Logbook L170, L325, section 13.*
* Origin of the door look-ahead change is unknown. *Logbook L316.*
* Dataset licence resolved: data CC BY 4.0, code MIT (ResPlan README). *Logbook L318.*
* Project report updated 25 Oct (54 pages after the Chapter 2 rewrite from the seven survey papers, with an appendix of timeline, app screenshots and publication proof); report, paper and survey are uncommitted. *Logbook section 13.*
* Research paper draft (`paper/`, 10 pages) has open placeholders: submission details, designations and e-mails, base-paper page range, ResPlan authors and venue. *Logbook section 13.*
* **Open at the end of 13 Dec (detail: logbook 13.47 C, D, G):** `phase2/paper` and `phase2/report` carry the earlier 13 Dec numbers (844/92, 368 tests, 17 checks) and need 1,143/99, 386, 23/19 and the new data; the Phase 2 deck, guide, brief, explainer, survey update and diary are not written; the one earlier concurrent-browser miss is unexplained (probable cause fixed: a grid search on the page thread); the 23 Oct scorer-ablation CSV and the 27 Oct `data/generated/` are lost; everything after commit `0484653` is uncommitted; author, venue and submission details for the paper are needed from the user. *Logbook section 13.47.*
* Sandbox resets previously lost work; commit often. *Logbook L21.*
* ~~N-WFC slower than WFC~~ **Fixed 8 Dec** (inefficient tile-ordering step in our own code, not nesting). The paper, report, BENCHMARKS.md and README were updated 12 Dec (13.43); the deck, guide, brief, explainer, survey and diary still report about 2x slower and the scorer at 1.5-2.3x; they need updating from `results/TABLES.md`. *Logbook sections 13.27, 13.35.*
* App: the one-floor "Living rooms" input allows 1 to 4 since 13 Dec (was 0 to 12); the app's one-floor path does not use `generate_multi_floor_building`; a "Failed to generate floor 1" error for 3 floors, 8 bed/8 bath/1 kit/2 balc was reported once and could not be reproduced. *Logbook sections 13.29, 13.30.*
* `docs/PRESENTATION_GUIDE.md` per-slide sections follow the previous slide order.
* Report figures: the building figures were drawn by earlier app versions; regenerating a seed today can give a mirrored layout (seed 498637), so they are examples, not bit-exact reproductions (`phase2/docs/REPRODUCIBILITY.md`, moved there on 13 Dec). *Logbook section 13.40.*
* Share codes only reproduce a layout on the code and tile set they were made with. *Logbook section 13.40.*
* Small requests admit few visibly different layouts (1 floor 3/3/1: 4 at a 10% difference, 34 at any difference, in 60 seeds), so "never repeated" is kept as never identical and as different as possible, not 10% different for ever. *Logbook section 13.41.*
* (Fixed 13 Dec: the API now kills a worker past its deadline and serves the least-used request first, `src/killable_pool.py`; an ordinary request sent during an overload was answered in 6.7 s in the live check, FUTURE_WORK F20 closed.) *Logbook sections 13.41, 13.44, 13.46.*
* The theme CSS (`src/themes.py`) is written for Streamlit 1.68's markup; re-check it after a Streamlit upgrade. *Logbook section 13.39.* *Logbook section 13.32.*
