# Code Change Log — fine-grained

All times **IST (UTC+5:30)**. Companion to `PROJECT_LOGBOOK.md`; summary in `CHANGE_OVERVIEW.md`.
No full code is reproduced; where code is quoted it is only a short excerpt (an identifier, a constant, or a one-line signature).

**Reliability of each part**
* **Part A (10 Jul – 17 Oct):** from the original project log only; no code history exists; unverified.
* **Part B (12 Jul scaffold; 17 Oct – 24 Oct):** from git commits (`git log`, `git show --numstat`, added definitions). Commit messages are quoted as the recorded intent; the "Definitions" lines were extracted mechanically from added lines and may list helpers that were only moved or renamed.
* One commit (`9cd73fe`) bundles work from several days; it is broken down by hand using its diff.

## Part A — Before git history (10 Jul – 17 Oct), **unverified against code**

Source: the original project log only. There is no commit history for this period, so none of these entries can be
checked against code, and no excerpts are available. Treat every item as a description of intent and reported
result. Identifier names are given only where the log named them.

**Core engine**
* 26 Jul 20:00 Tileset loader + baseline WFC engine (cell with fewest candidates collapses by weight; propagate; restart on contradiction). Demo and tests added. First 4×4 result exterior-heavy.
* 5 Aug 09:51 N-WFC added. (1) Tileset extended 16 → 58 tiles to satisfy subcompleteness (same-axis combinations 11/16, corner 8/16 before). (2) Subgrid solver: random restarts replaced by chronological backtracking (I-WFC). (3) Entrance edge code removed as an edge type; entrance became a semantic property of plain wall edges. 150/150 stress runs.
* 7 Aug 00:13 Validity checker: structural validity, reachability from the entrance, Layer-2 constraint-satisfaction rate; tests.
* 8 Aug 23:12 Renderer for floor-plan images.
* 13 Aug 15:42 Layer-2 propagation during generation; tile weighting (corridor/exterior tiles made rare fallbacks). Wiped by a sandbox reset, rebuilt 14 Aug 00:34.
* 14 Aug 09:15 Experiment harness E1–E3; 25 Aug 10:08 E4, E5, results summary.

**Learned scorer**
* 25 Aug 21:54 Graph utilities; two-layer pure-NumPy scorer; training script.
* 26 Aug 03:01 ResPlan loader (17,000 plans); 26 Aug 09:13 compatibility table updated from data, excluding corridor/entrance types.

**Repair, zoning, multi-floor**
* 27 Aug 10:55 Connectivity repair module. Entrance-tile variants lost in a reset (27 Aug 17:26); tileset at 345 tiles.
* 28 Aug 11:44 Streamlit app created.
* 29 Aug 08:34 Entrance-count cap. 29 Aug 19:36 Zoning module created (first macro planner).
* 29 Aug 22:09 Layer 2 forbids corridor/open edges between two non-corridor rooms; retry strategy adjusted; wall-cleanup module added; tileset 710 tiles.
* 29 Aug 23:10 Multi-floor module (up to 3 floors, staircase alignment).
* 30 Aug 10:08 Totals applied across floors; one living room per floor; doors only room-to-corridor; door module 30 Aug 10:12.
* 30 Aug (07:19–09:11 UTC): door highlighting; wall gaps; duplicate entrance; kitchen/living open paths; kitchen on the edge; corridors kept connected; bathroom ≤ 50% of bedroom and bedroom-adjacent; living larger than corridor; 5+ bedrooms.
* 30 Aug 20:18 Post-processing order changed so the entrance border step runs after room-connection enforcement.

**Rules and features**
* 31 Aug 19:24 Tests for balcony, second entrance, kitchen isolation; 31 Aug 20:44 balconies upper floors only.
* 1 Sep 19:09 Larger balconies for floors with fewer than 3 bedrooms; PDF export; 2 Sep 01:10 larger balconies when corridor > 30%.
* By 2 Sep 18:41: ~4,500 source lines, 85 tests, tileset 1,968 tiles (date reached not recorded).
* 4 Sep 18:00 Rule set v2: corridor ≤ 20%; balcony area tied to living; bedrooms/bathrooms identical per floor; kitchen ≥ 15% with second entrance; kitchen and stairs on the edge.
* 5 Sep 11:33 Bathroom ≤ 40% of bedroom. 5 Sep 15:34 Rule set v3: bathroom adjacent to bedroom and sharing width; rectangles/L-shapes only.
* 5–6 Sep Footprint-growing rewritten: solid near-square rectangle, then L-shape, then free-form; shape-quality comparison.
* 13 Sep 00:58 Bedroom width ≥ 30% of length. 13 Sep 19:39 Bathroom/bedroom shared-dimension logic rewritten.
* 13 Sep 20:37 2-cell same-type separation buffer; kitchen and staircase placed earlier; entrance-adjacent living room guarantee restored; retry-loop cut-off fixed; hard ceiling of 6 subgrids per bedroom/bathroom.

**Reserved-slot placement (dense requests)**
* 14 Sep 01:32 `dense_placement.py` created (isolated module, one narrow switch). Iterations: stacked blocks → shelf packing → bedroom+bathroom suites.
* 14 Sep 21:12–14 Sep 22:25 Integrated: trigger bed+bath ≥ 6; packer routes around the pinned staircase; one-column margin; shipped 14 Sep 22:25.
* 14–17 Sep: border-and-adjacent kitchen–living preference (later reversed); suite reserved before the corridor spine on floors with ≤ 2 bedrooms (upper-floor adjacency 25% → 75%); two bathroom-stacking attempts reverted.

**Sizing**
* 17 Sep 15:06 Corridor growth loop in the dense path; living-room growth capped after runaway sizes; 38% corridor relaxation removed.
* 17 Sep 19:39–17 Sep 19:45 Sizes re-validated against the grid actually used (shared multi-floor grid).
* 17 Sep 21:39 Bedrooms sized to 50% of the floor (normal path); kitchen = living; kitchen filters (not between bedrooms, far from living). A scripted edit deleted the dense branch and was restored the same day.
* 17–24 Sep: aspect-ratio floor ≈ 0.667 for bedrooms and living; ground-floor-only kitchen/living tried and reverted; kitchen seed rule broadened; balcony-dominance rewrite reverted; 30% living cap in both sizing functions; edge-strip balcony grower; dense-floor time multiplier 5 → 2; living+balcony cap for Layer-2 solvability.

**Planner overhaul (not shipped at the time)**
* 5–6 Oct Candidate: macro-plan scoring with best-of-N (40 plans per attempt); kitchen reserved as a corner rectangle with a corridor ring (`_reserve_kitchen_with_corridor_ring`); probe-based feasible sizing; larger bedrooms on 1–2 bedroom floors; balcony-before-living growth on upper floors.
* By 17 Oct: solver copies contained a door look-ahead (`_door_ok`, `_tile_room_types_for_assignment`, room types passed into the subgrid solver); origin unrecorded.


## Part B — From git (the 12 Jul scaffold commit, then 17 Oct – 24 Oct)

### 12 Jul 19:43 IST — `54f0360` — Initial project scaffold

Empty scaffold: README and experiment stubs (e1, e2, e3) with zero content.

**Files:** `README.md` +0/-0; `experiments/e1_time_vs_size.py` +0/-0; `experiments/e2_backtracking.py` +0/-0; `experiments/e3_solvability.py` +0/-0; `experiments/e4_case_studies.py` +0/-0; `experiments/e5_ablation.py` +0/-0; `requirements.txt` +7/-0; `src/nwfc.py` +0/-0; `src/tileset.py` +0/-0; `src/validity.py` +0/-0; `src/visualize.py` +0/-0; `src/wfc_core.py` +0/-0

### 17 Oct 22:52 IST — `94a3619` — Initial commit: N-WFC floor-plan generator (shipped state)

Imports the shipped state as the first real commit: `app.py`, source, tests, ResPlan data and licence files, `context_scorer.npz`, E1-E5 outputs under `data/generated/`, `PROJECT_HANDOVER.md`. No per-change detail exists before this point.

**Files:** `app.py` +520/-0; `data/context_scorer.npz` (binary); `data/generated/demo_floorplan_after.png` (binary); `data/generated/demo_floorplan_before.png` (binary); `data/generated/e1_time_vs_size.csv` +11/-0; `data/generated/e1_time_vs_size.png` (binary); `data/generated/e2_backtracking_rate.csv` +6/-0; `data/generated/e2_backtracking_rate.png` (binary); `data/generated/e3_solvability.csv` +4/-0; `data/generated/e3_solvability.png` (binary); `data/generated/e4_case_studies.md` +55/-0; `data/generated/e4_case_studies/case_1_seed4000.png` (binary); `data/generated/e4_case_studies/case_1_seed4001.png` (binary); `data/generated/e4_case_studies/case_2_seed4001.png` (binary); `data/generated/e4_case_studies/case_2_seed4003.png` (binary); `data/generated/e4_case_studies/case_3_seed4002.png` (binary); `data/generated/e4_case_studies/case_3_seed4004.png` (binary); `data/generated/e4_case_studies/case_4_seed4003.png` (binary); `data/generated/e4_case_studies/case_4_seed4005.png` (binary); `data/generated/e4_case_studies/case_5_seed4004.png` (binary); `data/generated/e4_case_studies/case_5_seed4007.png` (binary); `data/generated/e5_ablation.csv` +5/-0; `data/generated/e5_ablation.png` (binary); `data/resplan/LICENSE` +52/-0; …

### 17 Oct 22:52 IST — `c9c4c2c` — Add pending candidate files, patch and eval scripts (unvalidated)

Adds `PENDING_CANDIDATE/` (candidate `nwfc.py`, `wfc_core.py`, `zoning.py`, a 832-line patch against the shipped files, three evaluation scripts, checksums) marked unvalidated. `.gitignore` trimmed by 3 lines.

**Files:** `PENDING_CANDIDATE/SHA256SUMS.txt` +7/-0; `PENDING_CANDIDATE/candidate_vs_shipped.patch` +832/-0; `PENDING_CANDIDATE/nwfc.py` +392/-0; `PENDING_CANDIDATE/wfc_core.py` +394/-0; `PENDING_CANDIDATE/zoning.py` +2711/-0

### 17 Oct 23:20 IST — `6a71f26` — Apply candidate zoning, nwfc and wfc_core to src (regression matrix: 0/64 failures)

(no message body; see the files and definitions below)

**Files:** `src/nwfc.py` +21/-3; `src/wfc_core.py` +26/-1; `src/zoning.py` +595/-18

**Definitions added or changed (excerpt):** `src/nwfc.py`: `def solve_i_wfc`; `src/nwfc.py`: `def _tile_room_types_for_assignment`; `src/wfc_core.py`: `def _door_ok`; `src/zoning.py`: `def _reserve_kitchen_with_corridor_ring`; `src/zoning.py`: `def free`; `src/zoning.py`: `def rect_cells`; `src/zoning.py`: `def ring_of`; `src/zoning.py`: `def _touches_dense_bed`; `src/zoning.py`: `def _n4`; `src/zoning.py`: `def _neighbors4`; `src/zoning.py`: `def _macro_components`; `src/zoning.py`: `def score_macro_plan`; `src/zoning.py`: `def nbrs`; `src/zoning.py`: `def _plan_shortfalls`; `src/zoning.py`: `def _adapt_sizes_to_fit`; `src/zoning.py`: `def plan_subgrid_assignment_best`

### 17 Oct 23:45 IST — `52fd052` — Rectangular living room, single corridor, exact room counts

- zoning: re-place the living room as a solid rectangle chosen so the
  corridor stays in one piece (_regularize_living_room); the rest of the
  old living footprint becomes hallway.
- zoning: merge cut-off corridor pockets into a neighbouring room when
  the result stays rectangular (_absorb_corridor_pockets).
- zoning: score non-rectangular living rooms and split corridors, make
  kitchen/living contact costlier, and treat two same-type rooms merging
  (wrong room count) as effectively forbidden.
- zoning: keep searching up to 3x candidates while the best plan is
  still not clean.
- multi_floor: dense floors (bed+bath >= 6) get a grid one subgrid
  larger in each direction so the rules above are satisfiable.

Matrix (8 scenarios x 8 seeds): 0 failures, 0 room-count mismatches,
living room rectangular and corridor connected on every floor.

**Files:** `src/multi_floor.py` +5/-0; `src/zoning.py` +200/-5

**Definitions added or changed (excerpt):** `src/zoning.py`: `def _plan_is_clean`; `src/zoning.py`: `def _bbox_is_full`; `src/zoning.py`: `def _regularize_living_room`; `src/zoning.py`: `def _absorb_corridor_pockets`; `src/zoning.py`: `def corridor_cells`; `src/zoning.py`: `def access_ok`; `src/zoning.py`: `def _living_candidate_cost`

### 18 Oct 00:34 IST — `44a7a93` — Living room on the edge, surplus corridor to living, corridor always whole

- zoning: living-room rectangle search now strongly prefers a cell on
  the building edge; if the entrance does not touch it, the single
  connected corridor links them.
- zoning: _expand_living_into_surplus grows the living room (as whole
  strips, staying rectangular, <= 30% of the floor) into corridor cells
  that touch no other room, as long as the corridor stays in one piece
  and every room keeps its corridor access.
- zoning: a clean plan (rectangular living room on the edge, one
  connected corridor) is now an acceptance check for every floor.
- zoning: do not merge a corridor stub into a room when it sits beside
  the kitchen (fixes kitchen touching bedrooms/bathrooms).

Sweep (8 scenarios x 20 seeds = 160 buildings): 0 failures, 0 wrong
room counts, 0 non-rectangular living rooms, 0 living rooms off the
edge, 0 fragmented corridors.

**Files:** `src/zoning.py` +87/-6

**Definitions added or changed (excerpt):** `src/zoning.py`: `def _plan_is_clean`; `src/zoning.py`: `def _rooms_have_access`; `src/zoning.py`: `def _expand_living_into_surplus`; `src/zoning.py`: `def surplus`; `src/zoning.py`: `def n_corridor_pieces`

### 18 Oct 04:04 IST — `4516cb9` — Staircase touches corridor only; uniform flush bathroom suites

- zoning: place the staircase first (same corner on every floor) with a
  reserved corridor ring and a lane toward the centre so it cannot be
  walled in; later steps never put a room against it.
- zoning/dense_placement: bedroom + bathroom "suites" for every floor
  with both: each bathroom is as tall as its bedroom, flush against its
  full side, and all bathrooms on a floor have identical dimensions
  (reserve_suites; a second bathroom goes on the bedroom's other side).
- zoning: a plan is only accepted when it meets the layout rules:
  rectangular living room on the edge, one connected corridor, stairs
  touch corridor only, bathrooms touch only bedrooms/bathrooms/corridor,
  kitchen touches no bedroom/bathroom/living room, bedrooms never touch
  the living room, balconies and bedrooms are rectangles, no room split
  into extra pieces (diagonal contact counts).
- zoning: grow the grid until a plan meeting those rules exists
  (grow_grid_for_layout_rules, used by compute_grid_size_for_rooms and
  the multi-floor builder); the generator fails soft on grids where none
  exists and re-plans cheaply instead of re-solving tiles.
- nwfc/wfc_core: shared boundary lines and corners go to the
  higher-priority zone (living > kitchen > bedroom > balcony > bathroom,
  corridor last) so room sizes no longer depend on solve order.
  Staircases and balconies (except against bedrooms) keep the original
  first-solved rule.
- solver per-attempt time cap 7s -> 4s.

Sweep (8 scenarios x 12 seeds = 96 buildings, 1-3 floors): 0 failures,
0 wrong room counts, every rule holds on every floor except one
bathroom off-flush by a tile row.

**Files:** `src/dense_placement.py` +101/-1; `src/multi_floor.py` +4/-6; `src/nwfc.py` +72/-2; `src/wfc_core.py` +22/-0; `src/zoning.py` +382/-65

**Definitions added or changed (excerpt):** `src/dense_placement.py`: `def suite_bath_dims`; `src/dense_placement.py`: `def reserve_suites`; `src/dense_placement.py`: `def collides`; `src/dense_placement.py`: `def rect`; `src/dense_placement.py`: `def pack`; `src/nwfc.py`: `def solve_i_wfc`; `src/nwfc.py`: `def _line_rank`; `src/nwfc.py`: `def _owner_ids`; `src/nwfc.py`: `def _line_owner_ids`; `src/nwfc.py`: `def _corner_owner_ids`; `src/zoning.py`: `def nbrs8`; `src/zoning.py`: `FORBID_LIV_BALC_CONTACT = True`; `src/zoning.py`: `def _macro_bbox`; `src/zoning.py`: `def _macro_flush`; `src/zoning.py`: `def _stairs_touch_only_corridor`; `src/zoning.py`: `def _clean_plan_exists`; …

### 18 Oct 11:06 IST — `781a263` — Cap corridor share: trim spare corridor, choose grids for it

- zoning: estimated_tile_corridor_share() predicts the finished tile-level
  corridor share from a macro plan using the boundary-ownership rules
  (accurate to within ~1 point on average, never an underestimate).
- zoning: _trim_corridor() gives spare corridor cells to rooms as whole
  strips (kitchen, living room, balconies, bedrooms; whole suites together
  so all bathrooms stay equal) while every layout rule still holds. The
  best-scoring plans are trimmed and the lowest-corridor one is kept.
- zoning: choose_shared_grid() picks ONE grid for all floors: smallest
  area on which every floor reliably gets clean plans within the corridor
  target. Candidates are evaluated in parallel (fork workers, only from a
  single-threaded process) and cached in memory and in data/grid_cache.json.
- zoning: the generator accepts a floor's plan only if it is clean AND its
  estimated corridor share is under CORRIDOR_ACCEPT_SHARE; it re-plans
  (cheap) otherwise, and fails soft on grids where no clean plan exists.
- nwfc: bathrooms now win shared boundary lines over bedrooms (priority
  living > kitchen > bathroom > bedroom > balcony), so bathrooms keep full
  size however many bedrooms touch them; bedrooms may only touch bathrooms
  that are flush with them.
- zoning: balcony/bathroom/kitchen contact rules, split-room penalty,
  rectangular balconies.
- test: test_single_floor_default_scenario_is_fast now sizes its grid with
  compute_grid_size_for_rooms (the supported API the app uses) instead of
  the plain sizing function; the timed section is unchanged.

Sweep (8 scenarios x 12 seeds = 168 floors): 0 generation failures, 0 wrong
room counts, 158 of 168 floors at or under 24% corridor (mean 15-21% per
scenario, max 26.5%); every layout rule holds on every floor.

**Files:** `src/multi_floor.py` +4/-6; `src/nwfc.py` +1/-1; `src/zoning.py` +445/-67; `tests/test_new_features.py` +5/-1

**Definitions added or changed (excerpt):** `src/zoning.py`: `CORRIDOR_TRIM_TARGET = 0.18`; `src/zoning.py`: `CORRIDOR_ACCEPT_SHARE = 0.20`; `src/zoning.py`: `TRIM_SHORTLIST = 12`; `src/zoning.py`: `KITCHEN_TO_LIVING_MAX = 0.9`; `src/zoning.py`: `KITCHEN_TO_LIVING_STRETCH = 2.0`; `src/zoning.py`: `def estimated_tile_corridor_share`; `src/zoning.py`: `def _trim_corridor`; `src/zoning.py`: `def comp_counts`; `src/zoning.py`: `def cells_of`; `src/zoning.py`: `def size_ok`; `src/zoning.py`: `def strips_of`; `src/zoning.py`: `def valid_after`; `src/zoning.py`: `def suite_move`; `src/zoning.py`: `def plan_subgrid_assignment_best`; `src/zoning.py`: `def trimmed_version`; `src/zoning.py`: `GRID_CACHE_VERSION = "2026-10-18a"`; …

### 18 Oct 11:08 IST — `6fae67d` — Housekeeping: real requirements, README, pytest config, CI, reproducibility tests

- requirements.txt listed a nonexistent 'mathplot' package and omitted
  matplotlib and streamlit; replaced with the real runtime dependencies,
  plus requirements-dev.txt.
- pyproject.toml with pytest settings and a 'slow' marker; the
  generation-heavy suite is marked slow.
- GitHub Actions workflow running the fast tests on Python 3.12 and 3.14.
- README describing setup, pipeline, enforced rules, measured behaviour and
  known limitations.
- tests/test_reproducibility.py: same seed gives the same layout, regardless
  of call order or global random state.

**Files:** `.github/workflows/tests.yml` +21/-0; `README.md` +106/-0; `pyproject.toml` +13/-0; `requirements-dev.txt` +2/-0; `requirements.txt` +3/-7; `tests/test_new_features.py` +3/-0; `tests/test_reproducibility.py` +36/-0

**Definitions added or changed (excerpt):** `tests/test_reproducibility.py`: `ROOM_COUNTS = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}`; `tests/test_reproducibility.py`: `def tileset`; `tests/test_reproducibility.py`: `def _fingerprint`; `tests/test_reproducibility.py`: `def test_same_seed_gives_same_layout`; `tests/test_reproducibility.py`: `def test_different_seeds_give_different_layouts`; `tests/test_reproducibility.py`: `def test_result_does_not_depend_on_call_order_or_global_random_state`

### 18 Oct 11:16 IST — `bf8701b` — Add FloorPlan model and explicit constraint rules; fix bedroom corner ownership

- floorplan.py: structured view of a finished tile grid: rooms (type, cells,
  bbox, area, rectangularity, aspect), doors/openings, a physical adjacency
  graph, a connection graph, reachability, JSON export.
- constraints.py: the layout rules as named, documented, independently
  testable constraints (hard: room counts, rectangular rooms, living room on
  the edge, connected corridor, corridor cap, staircase touches corridor only,
  uniform and flush bathrooms, bathroom/kitchen/bedroom contact rules,
  balcony on the exterior, reachability, no isolated rooms; soft: one door per
  room, room proportions, balcony shape, kitchen/living balance, living share).
  validate_floorplan / validate_building return reports with violations and a
  0-100 quality score; building rules cover staircase alignment, total counts
  and no ground-floor balcony.
- The validator is an independent re-check of the finished grid. Run against
  96 generated buildings it found a real defect: a bedroom missing a corner
  tile where bedroom, balcony and corridor meet. Bedrooms now win mixed
  corners in nwfc._owner_ids; the defect is gone and generation still has 0
  failures.
- tests/test_floorplan_constraints.py: 24 unit tests on hand-drawn plans and
  one end-to-end check on a generated floor.

**Files:** `src/constraints.py` +510/-0; `src/floorplan.py` +249/-0; `src/nwfc.py` +5/-3; `tests/test_floorplan_constraints.py` +239/-0

**Definitions added or changed (excerpt):** `src/constraints.py`: `ROOM_TYPES_COUNTED = ("BED", "BATH", "KIT", "LIV", "BALC")`; `src/constraints.py`: `BUILDING_COUNTED = ("BED", "BATH", "KIT", "BALC")`; `src/constraints.py`: `RECTANGULAR_TYPES = ("BED", "BATH", "KIT", "LIV")`; `src/constraints.py`: `class Severity`; `src/constraints.py`: `HARD = "hard"`; `src/constraints.py`: `SOFT = "soft"`; `src/constraints.py`: `class Violation`; `src/constraints.py`: `class Requirements`; `src/constraints.py`: `class Constraint`; `src/constraints.py`: `def check`; `src/constraints.py`: `def _v`; `src/constraints.py`: `def register`; `src/constraints.py`: `def default_constraints`; `src/constraints.py`: `class RoomCounts`; `src/constraints.py`: `class RoomsRectangular`; `src/constraints.py`: `class LivingRoomOnEdge`; …

### 18 Oct 12:12 IST — `619e6d1` — Benchmark suite, layout-rules switch, and layout diversity

- benchmark.py: trial runners (baseline WFC, N-WFC, full zoned pipeline),
  statistics (mean/std/p95, Wilson intervals), peak memory, layout diversity
  (distinct layouts, distinct up to mirroring, mean distance) and a parallel
  runner (fork workers from a single-threaded process only).
- experiments/benchmarks.py: experiments A-E (WFC vs N-WFC, pipeline
  scalability, constraint levels, tileset size, seeds) plus a comparison of
  shipped / candidate-checkpoint / current generators judged by the same
  independent validator; make_report.py renders the result tables.
- zoning.ENFORCE_LAYOUT_RULES switches the rule layer off for the
  constraint-level experiment.
- Diversity: the first benchmark showed the pipeline gave only 3-4 distinct
  layouts per request across 20 seeds (15-20% distinct). Now each building
  is mirrored at random (same mirror on every floor so staircases stay
  aligned), suite order is shuffled, and the final plan is picked at random
  among the near-best, all seeded. 58-75% of layouts are now distinct with
  every rule still holding.
- tests: 9 benchmark-library tests.

**Files:** `experiments/benchmarks.py` +397/-0; `experiments/make_report.py` +133/-0; `src/benchmark.py` +295/-0; `src/dense_placement.py` +7/-2; `src/multi_floor.py` +3/-1; `src/zoning.py` +46/-4; `tests/test_benchmark.py` +85/-0

**Definitions added or changed (excerpt):** `experiments/benchmarks.py`: `HERE = os.path.dirname(os.path.abspath(__file__))`; `experiments/benchmarks.py`: `ROOT = os.path.dirname(HERE)`; `experiments/benchmarks.py`: `RESULTS = os.path.join(ROOT, "results")`; `experiments/benchmarks.py`: `TILESET_PATH = os.path.join(ROOT, "data", "tileset_core.json")`; `experiments/benchmarks.py`: `SIZES = [(7, 2, 4), (10, 3, 4), (13, 4, 4), (16, 5, 4), (19, 6, 4), (25, 8, 4), (31, 10, 4`; `experiments/benchmarks.py`: `REQUESTS = {`; `experiments/benchmarks.py`: `def save`; `experiments/benchmarks.py`: `def plot`; `experiments/benchmarks.py`: `def n_trials`; `experiments/benchmarks.py`: `def exp_a`; `experiments/benchmarks.py`: `def draw`; `experiments/benchmarks.py`: `def exp_b`; `experiments/benchmarks.py`: `def _level_trial`; `experiments/benchmarks.py`: `def exp_c`; `experiments/benchmarks.py`: `def _subset_tileset`; `experiments/benchmarks.py`: `def exp_d`; …

### 18 Oct 12:46 IST — `1b50519` — Exact corridor estimate; acceptance at the real 24% cap; architecture doc

- nwfc._owner_assignment: the solver's boundary-ownership rule as a function
  returning the winning type; _owner_ids uses it.
- zoning.estimated_tile_corridor_share now applies that exact rule (including
  the first-solved rule for stairs and balconies), so it equals the real
  tile-level corridor share (0.00 difference on 64 floors; it was off by 1.0
  on average and up to 5.5 before) and is correct for mirrored plans.
- CORRIDOR_ACCEPT_SHARE = 0.239: the real cap, no padding for estimator
  error; up to 24 re-plans per floor to find a plan under it.
- tests: the estimate equals the real share (with and without mirroring) and
  accepted plans respect the cap.
- docs/ARCHITECTURE.md.

Sweep (8 mixes x 20 seeds = 160 buildings, 280 floors, independent checker):
0 generation failures; 272 of 280 floors pass every hard rule (the other 8
are corridor overruns on the densest mixes, 24.2-24.6%).

**Files:** `docs/ARCHITECTURE.md` +90/-0; `src/nwfc.py` +18/-7; `src/zoning.py` +23/-21; `tests/test_corridor_estimate.py` +39/-0

**Definitions added or changed (excerpt):** `src/nwfc.py`: `def _owner_assignment`; `src/nwfc.py`: `def _owner_ids`; `src/zoning.py`: `CORRIDOR_ACCEPT_SHARE = 0.239`; `src/zoning.py`: `GRID_CACHE_VERSION = "2026-10-18c"`; `tests/test_corridor_estimate.py`: `def tileset`; `tests/test_corridor_estimate.py`: `def test_estimate_equals_actual_tile_share`; `tests/test_corridor_estimate.py`: `def test_accepted_plans_respect_the_corridor_cap`

### 18 Oct 12:55 IST — `eee2ed3` — Parallel ranked generation, REST API, container image

- service.py: generate_candidates / generate_best run N seeds in parallel,
  re-check each with the independent validator and return them ranked
  (valid first, fewer hard violations, higher quality, less corridor). Every
  candidate is exactly what generate_multi_floor_building(seed=...) returns.
  A process pool (spawn, tileset loaded per worker) serves threaded hosts.
- api.py: FastAPI app. POST /generate (rooms, floors, seed, candidates, top,
  render), GET /health; request validation; PNG rendering on request.
- parallel.py: run_parallel moved out of benchmark.py.
- multi_floor.plan_shared_grid exposes the grid choice so callers can warm
  the cache once before fanning out.
- Dockerfile (python:3.12-slim, non-root, 309 MB), .dockerignore, and a CI
  job that builds the image and smoke-tests the container. Built and run
  locally with podman: cold two-floor request 7.6 s (one-off grid search),
  warm 1.3 s for 4 candidates.
- tests: 5 service tests, 9 API tests.

**Files:** `.github/workflows/tests.yml` +15/-1; `Dockerfile` +25/-0; `requirements-api.txt` +4/-0; `src/api.py` +135/-0; `src/benchmark.py` +2/-22; `src/multi_floor.py` +16/-7; `src/parallel.py` +29/-0; `src/service.py` +136/-0; `tests/test_api.py` +65/-0; `tests/test_service.py` +50/-0

**Definitions added or changed (excerpt):** `src/api.py`: `ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`; `src/api.py`: `TILESET_PATH = os.environ.get("NWFC_TILESET", os.path.join(ROOT, "data", "tileset_core.jso`; `src/api.py`: `VERSION = "0.1.0"`; `src/api.py`: `class Rooms`; `src/api.py`: `class GenerateRequest`; `src/api.py`: `class GenerateResponse`; `src/api.py`: `def to_internal`; `src/api.py`: `def _render_png`; `src/api.py`: `def create_app`; `src/api.py`: `def health`; `src/api.py`: `def generate`; `src/multi_floor.py`: `def plan_shared_grid`; `src/parallel.py`: `def run_parallel`; `src/service.py`: `class Candidate`; `src/service.py`: `def rank_key`; `src/service.py`: `def to_dict`; …

### 18 Oct 12:57 IST — `e98624d` — Record contradictions: where, why, how many backtracks, recovered or not

- wfc_core.Contradiction carries the cell and cause; solve(events=...) lists
  every full-grid restart.
- nwfc: NWFCResult.events (one per exterior backtrack: failing subgrid, redone
  subgrid, subgrids discarded, triggering error) and contradiction_report()
  with hotspots; failures raise NWFCError (a RuntimeError) carrying the same
  history and the subgrid it gave up at; debug logging per backtrack.
- benchmark: failed trials record where and why; experiment D reports the
  share of failures that were preconstraint contradictions. On the curated
  16-tile set every N-WFC failure is a subgrid contradictory before it made a
  choice: the signature of a tileset that is not subcomplete.
- tests: 6 tests on real recovering and failing cases with pinned seeds.

**Files:** `experiments/benchmarks.py` +7/-0; `src/benchmark.py` +16/-2; `src/nwfc.py` +50/-7; `src/wfc_core.py` +22/-5; `tests/test_contradictions.py` +74/-0

**Definitions added or changed (excerpt):** `src/benchmark.py`: `def _preconstraint_failures`; `src/nwfc.py`: `class NWFCError`; `src/nwfc.py`: `def __init__`; `src/nwfc.py`: `def contradiction_report`; `src/wfc_core.py`: `def __init__`; `src/wfc_core.py`: `def solve`; `tests/test_contradictions.py`: `BASE = Tileset.load("data/tileset_core.json")`; `tests/test_contradictions.py`: `def subset`; `tests/test_contradictions.py`: `def test_contradiction_carries_cell_and_cause`; `tests/test_contradictions.py`: `def test_wfc_restart_is_recorded_with_its_cell`; `tests/test_contradictions.py`: `def test_wfc_events_are_optional`; `tests/test_contradictions.py`: `def test_nwfc_recovers_and_reports_where_it_struggled`; `tests/test_contradictions.py`: `def test_nwfc_failure_carries_the_history`; `tests/test_contradictions.py`: `def test_curated_tileset_fails_before_any_collapse`

### 18 Oct 12:59 IST — `20870c9` — Generation traces and animated GIFs of WFC and N-WFC

- generation_trace.py: trace_wfc (one frame per collapse, plus contradictions
  and the restart) and trace_nwfc (one frame per solved subgrid and per
  exterior backtrack; failures are shown), render_frame / render_gif with a
  decided-room-types panel and an entropy panel.
- nwfc.solve_nwfc(progress=...) callback after every solved subgrid and
  backtrack.
- experiments/make_animation.py renders docs/media/*.gif: baseline WFC, N-WFC,
  and a real N-WFC run with contradictions and recovery.
- tests: 5 trace tests (not named trace.py, which would shadow the standard
  library module).

**Files:** `docs/media/nwfc_4x4.gif` (binary); `docs/media/nwfc_with_backtracking.gif` (binary); `docs/media/wfc_13x13.gif` (binary); `experiments/make_animation.py` +33/-0; `src/generation_trace.py` +177/-0; `src/nwfc.py` +11/-1; `tests/test_generation_trace.py` +46/-0

**Definitions added or changed (excerpt):** `experiments/make_animation.py`: `ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`; `experiments/make_animation.py`: `OUT = os.path.join(ROOT, "docs", "media")`; `src/generation_trace.py`: `class Frame`; `src/generation_trace.py`: `def _types_and_entropy`; `src/generation_trace.py`: `def trace_wfc`; `src/generation_trace.py`: `def trace_nwfc`; `src/generation_trace.py`: `def snapshot`; `src/generation_trace.py`: `def box`; `src/generation_trace.py`: `def on_progress`; `src/generation_trace.py`: `def render_frame`; `src/generation_trace.py`: `def _rgb`; `src/generation_trace.py`: `def render_gif`; `tests/test_generation_trace.py`: `BASE = Tileset.load("data/tileset_core.json")`; `tests/test_generation_trace.py`: `def test_wfc_trace_ends_complete_and_gets_more_decided`; `tests/test_generation_trace.py`: `def test_wfc_trace_shows_a_contradiction_and_the_restart`; `tests/test_generation_trace.py`: `def test_nwfc_trace_has_one_frame_per_subgrid`; …

### 18 Oct 13:01 IST — `3196878` — Configuration, logging and type hints

- config.py: GenerationConfig (validated, JSON load/save), apply_config /
  current_config over the planner's tuning constants, setup_logging;
  configs/default.json. The grid-cache key now includes the settings that
  decide which grid wins.
- zoning/multi_floor log the grid choice, fail-soft modes and a per-floor
  summary through the 'nwfc' logger (the library never configures logging).
- PER_ATTEMPT_TIME_CAP and GRID_SEARCH_TIME_BUDGET are settings, not literals.
- Type hints on the public entry points (choose_shared_grid,
  compute_grid_size_for_rooms, solve_zoned_with_exact_counts,
  plan_subgrid_assignment_best, estimated_tile_corridor_share,
  plan_shared_grid, generate_multi_floor_building).
- tests: 11 config tests.

**Files:** `configs/default.json` +11/-0; `src/config.py` +106/-0; `src/multi_floor.py` +13/-6; `src/zoning.py` +46/-12; `tests/test_config.py` +68/-0

**Definitions added or changed (excerpt):** `src/config.py`: `class GenerationConfig`; `src/config.py`: `def validate`; `src/config.py`: `def from_dict`; `src/config.py`: `def load`; `src/config.py`: `def save`; `src/config.py`: `def current_config`; `src/config.py`: `def apply_config`; `src/config.py`: `def setup_logging`; `src/multi_floor.py`: `def plan_shared_grid`; `src/multi_floor.py`: `def generate_multi_floor_building`; `src/zoning.py`: `def compute_grid_size_for_rooms`; `src/zoning.py`: `def estimated_tile_corridor_share`; `src/zoning.py`: `def plan_subgrid_assignment_best`; `src/zoning.py`: `def solve_zoned_with_exact_counts`; `src/zoning.py`: `PER_ATTEMPT_TIME_CAP = 4.0`; `src/zoning.py`: `GRID_SEARCH_TIME_BUDGET = 30.0`; …

### 18 Oct 13:49 IST — `5ea181c` — Pick among all acceptable plans for diversity; warm the grid cache in experiments

- zoning: the final plan is chosen at random among every plan that is clean
  and under the corridor cap (the cap is the requirement), not only the
  near-minimum-corridor ones; distinct-up-to-mirroring layouts per request
  roughly doubled (medium 1f: 20% -> 40% of 20 seeds) with the same mean
  corridor and every plan still valid.
- experiments: the grid search is done once before fanning trials out to
  workers (otherwise each worker started its own search, oversubscribed the
  machine and the first trials took ~46 s instead of ~2.5 s), and the true
  cold-start cost of each request is recorded separately.

**Files:** `experiments/benchmarks.py` +25/-1; `experiments/make_report.py` +2/-2; `src/zoning.py` +11/-6

**Definitions added or changed (excerpt):** `experiments/benchmarks.py`: `def warm_grid`; `src/zoning.py`: `GRID_CACHE_VERSION = "2026-10-18d"`

### 18 Oct 14:44 IST — `1d74169` — Deterministic, realistic grid search; room counts in grid choice and plan acceptance

Found while re-running the benchmarks: the dense request's grid came out
different on consecutive cold runs (9x13 vs 11x8) and several results
depended on machine speed.

- choose_shared_grid is deterministic: candidates are evaluated in batches,
  and once one grid is feasible only grids up to 35% larger in area are
  considered; the wall-clock budget is a 600 s safety net, not a decision rule.
- The pool's manager thread is joined (shutdown(wait=True)): left running, it
  made the next search in the same process see an extra thread and silently
  run sequentially (5x slower: 125 s vs 24 s for the same request).
- Fallback grids are ranked by best-case corridor share, which is what a
  generator that re-plans and keeps the best actually achieves, and a much
  larger grid must buy more than a point.
- The grid probe mirrors a real build: the ground floor's staircase is forced
  onto the floors above, which is what makes them harder.
- Room counts (no split or merged rooms) are part of the grid probe and of the
  generator's plan acceptance; a balcony split into three pieces on one grid
  produced buildings with the wrong total (6 of 20).
- tests: grid search determinism, no leftover threads, caching.

Sweep (8 mixes x 20 seeds = 160 buildings, 280 floors): 0 generation
failures, correct room counts everywhere, 272 of 280 floors pass every hard
rule (the rest are corridor overruns of 0.1-1 point on the densest mixes).

**Files:** `configs/default.json` +1/-1; `src/config.py` +1/-1; `src/zoning.py` +84/-41; `tests/test_grid_search.py` +48/-0

**Definitions added or changed (excerpt):** `src/zoning.py`: `def _plan_counts_match`; `src/zoning.py`: `GRID_SEARCH_TIME_BUDGET = 600.0  # a safety net only: the search is deterministic unless t`; `src/zoning.py`: `GRID_CACHE_VERSION = "2026-10-18i"`; `src/zoning.py`: `def _grid_quality_floors`; `tests/test_grid_search.py`: `COUNTS = [{"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}]`; `tests/test_grid_search.py`: `def isolated_cache`; `tests/test_grid_search.py`: `def _cold_search`; `tests/test_grid_search.py`: `def test_same_answer_every_time_and_regardless_of_workers`; `tests/test_grid_search.py`: `def test_no_threads_left_behind`; `tests/test_grid_search.py`: `def test_result_is_cached_in_memory_and_on_disk`; `tests/test_grid_search.py`: `def test_search_has_a_deterministic_area_bound`

### 18 Oct 15:30 IST — `d4b4cf8` — Benchmark results and report

Final run of experiments A-E and the version comparison on commit 1d74169
(clean tree), with the interpretation in docs/BENCHMARKS.md: N-WFC is not
faster than baseline WFC on this tileset (about 2.0x slower; its advantage is
constant memory); each constraint level buys something specific; on the curated
non-subcomplete tileset and at 5% of the tiles every N-WFC failure is a
subgrid contradictory before it made a choice; reproducibility is exact;
diversity is limited by the rules (30-40% distinct up to mirroring for
single-floor requests); the shipped code passes the full rule check in 0% of
buildings, the current code in 100% (80% for the large 2-floor request).

**Files:** `docs/BENCHMARKS.md` +216/-0

### 18 Oct 15:30 IST — `86440b8` — README: validator, service, API, container, benchmarks, traces, configuration

(no message body; see the files and definitions below)

**Files:** `README.md` +110/-69

### 18 Oct 16:58 IST — `f36de86` — Vary suite packing and enforce distinct layouts

Suite blocks are packed with varied shelf width, corner and rotation
(rigid moves: flush bathrooms, uniform bath size and the corridor cap are
unchanged). The macro search interleaves varied and plain candidates; grid
choice stays on plain packing. Add diversity.py (layout distance, history),
distinct selection in service.generate_candidates and min_distance /
avoid_repeats in the API.

**Files:** `README.md` +12/-2; `docs/ARCHITECTURE.md` +14/-0; `src/api.py` +23/-3; `src/dense_placement.py` +68/-7; `src/diversity.py` +89/-0; `src/service.py` +66/-6; `src/zoning.py` +27/-8; `tests/test_api.py` +21/-2; `tests/test_diversity.py` +50/-0; `tests/test_service.py` +20/-0

**Definitions added or changed (excerpt):** `src/dense_placement.py`: `def _reserve_suites_upright`; `src/dense_placement.py`: `def _shift_block`; `src/dense_placement.py`: `def reserve_suites`; `src/diversity.py`: `DEFAULT_MIN_DISTANCE = 0.10`; `src/diversity.py`: `HISTORY_LIMIT = 500`; `src/diversity.py`: `def signature`; `src/diversity.py`: `def _mirror`; `src/diversity.py`: `def layout_distance`; `src/diversity.py`: `def nearest_distance`; `src/diversity.py`: `class LayoutHistory`; `src/diversity.py`: `def __init__`; `src/diversity.py`: `def get`; `src/diversity.py`: `def add`; `src/diversity.py`: `def clear`; `src/service.py`: `def signature`; `src/service.py`: `def _generate_batch`; …

### 18 Oct 22:46 IST — `1dc9b91` — Second entrance: use a corridor cell beside the kitchen, not a kitchen cell

Carving the entrance out of the kitchen left an L-shaped or missing kitchen,
so no plan was ever clean, room counts never matched and a 3-floor request
spent every attempt (20 s or more) and came back without a kitchen. Require
the second entrance only where a border corridor cell next to the kitchen
exists.

**Files:** `src/zoning.py` +20/-34; `tests/test_second_entrance.py` +30/-0

**Definitions added or changed (excerpt):** `tests/test_second_entrance.py`: `REQUEST = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}`; `tests/test_second_entrance.py`: `def tileset`; `tests/test_second_entrance.py`: `def test_kitchen_survives_second_entrance`

### 18 Oct 23:45 IST — `cc4c15d` — Scatter suites, faster grid search, prebuilt grids, dead code removed

- reserve_suites: optional scatter mode (two groups of flush, uniform
  suites in different corners, corridor gap between them)
- grid search: macro-level corridor estimate (identical results), living
  room costing without plan copies, plan reuse between probe passes; in a
  threaded host (Streamlit) the search runs in a child process so it can
  use all cores instead of one
- data/grid_cache_prebuilt.json + experiments/prebuild_grids.py: grid
  choices for 224 common requests, so their first request needs no search
- remove unused module/functions and imports; tests for the above

**Files:** `Dockerfile` +1/-1; `README.md` +10/-6; `data/grid_cache_prebuilt.json` +898/-0; `docs/ARCHITECTURE.md` +15/-1; `experiments/prebuild_grids.py` +59/-0; `src/benchmark.py` +1/-11; `src/config.py` +1/-1; `src/dense_placement.py` +56/-28; `src/grid_search_cli.py` +26/-0; `src/living_room_door.py` +0/-128; `src/multi_floor.py` +0/-2; `src/repair.py` +0/-53; `src/service.py` +1/-1; `src/zoning.py` +119/-110; `tests/test_config.py` +1/-0; `tests/test_grid_search.py` +29/-0; `tests/test_suites.py` +50/-0

**Definitions added or changed (excerpt):** `experiments/prebuild_grids.py`: `ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`; `experiments/prebuild_grids.py`: `def requests`; `experiments/prebuild_grids.py`: `def floor_counts`; `experiments/prebuild_grids.py`: `def main`; `src/dense_placement.py`: `def _scatter_suites`; `src/grid_search_cli.py`: `def main`; `src/zoning.py`: `def _living_context`; `src/zoning.py`: `def _living_candidate_cost`; `src/zoning.py`: `def owns_corridor`; `src/zoning.py`: `def _grid_quality_floors`; `src/zoning.py`: `def _search_in_child_process`; `tests/test_grid_search.py`: `def test_threaded_host_searches_in_a_child_process_and_gets_the_same_grid`; `tests/test_grid_search.py`: `def test_prebuilt_grids_cover_common_requests`; `tests/test_suites.py`: `def box`; `tests/test_suites.py`: `def flush`; `tests/test_suites.py`: `def test_every_variant_keeps_bathrooms_flush_uniform_and_inside`; …

### 19 Oct 01:57 IST — `9ac0cfd` — Kitchen/bedroom share rules, edge-based suite arrangement, larger minimum grid

- rules: kitchen at most 20% of the floor, bedrooms at least 25% (hard),
  at most two suites per building edge (soft); validator checks all three
  and validate_building now passes every threshold to each floor
- zoning.estimated_tile_shares: exact tile share of every room type;
  sizes balanced to the target, trim grows bedrooms first and caps the
  kitchen, plan selection prefers plans meeting shares and the edge rule,
  grid search counts only plans that meet the shares
- dense_placement: suites placed against building edges (max two per
  edge), replacing the corner scatter
- grid search never picks fewer than 18 subgrids per bedroom, kitchen and
  living room, so there is room to arrange; prebuilt grids rebuilt
- app: avoids repeating a layout already shown in the session (Random
  seed); single-floor path uses the shared grid search
- tests and docs updated

**Files:** `README.md` +20/-14; `app.py` +48/-14; `data/grid_cache_prebuilt.json` +552/-552; `docs/ARCHITECTURE.md` +27/-10; `src/constraints.py` +58/-3; `src/dense_placement.py` +62/-39; `src/zoning.py` +127/-32; `tests/test_corridor_estimate.py` +46/-0; `tests/test_floorplan_constraints.py` +31/-2; `tests/test_grid_search.py` +2/-1; `tests/test_suites.py` +34/-4

**Definitions added or changed (excerpt):** `src/constraints.py`: `class KitchenShare`; `src/constraints.py`: `def check`; `src/constraints.py`: `class BedroomShare`; `src/constraints.py`: `class SuitesPerEdge`; `src/dense_placement.py`: `def _edge_suites`; `src/dense_placement.py`: `def edges_touched`; `src/zoning.py`: `KITCHEN_MAX_SHARE = 0.20`; `src/zoning.py`: `BEDROOM_MIN_SHARE = 0.25`; `src/zoning.py`: `BEDROOM_TARGET_SHARE = 0.27`; `src/zoning.py`: `KITCHEN_TARGET_SHARE = 0.17`; `src/zoning.py`: `LIVING_MAX_SHARE = 0.27`; `src/zoning.py`: `MAX_SUITES_PER_EDGE = 2`; `src/zoning.py`: `GRID_CELLS_PER_MAIN_ROOM = 18`; `src/zoning.py`: `def _share_problems`; `src/zoning.py`: `def _max_suites_on_an_edge`; `src/zoning.py`: `def _balance_sizes`; …

### 19 Oct 05:53 IST — `cb446bf` — Bedroom proportions: long:short side 1.25 to 1.5, enforced three ways

- rule: every bedroom's long side is 1.25-1.5x its short side, on the finished
  tiles (hard in the validator: bedroom_ratio)
- planner: a bedroom of h x w cells is (3h+1) x (3w+1) tiles less a row/column
  per bathroom beside it; dense_placement.bed_dims picks only valid shapes
  (seeded draw between the planned area and 1.6x, never smaller);
  zoning._bedroom_tile_dims predicts the finished size exactly and
  _plan_is_clean rejects any plan whose bedrooms would be wrong
- trim grows bedrooms and suites up to three strips at once (shape changes
  need it); bedrooms without bathrooms go through the suite packer
- upper floors that cannot use the ground-floor staircase raise
  PlanNotEligible (strict mode); generate_multi_floor_building retries the
  building with a derived seed, up to four times (was ~110 s of re-plans)
- grid probes use the seeded shape draw too; prebuilt grids rebuilt
- tests and docs updated; test helper uses the shared grid search

**Files:** `README.md` +8/-1; `data/grid_cache_prebuilt.json` +472/-472; `docs/ARCHITECTURE.md` +21/-0; `src/constraints.py` +19/-0; `src/dense_placement.py` +109/-15; `src/multi_floor.py` +32/-3; `src/zoning.py` +89/-36; `tests/test_corridor_estimate.py` +35/-0; `tests/test_floorplan_constraints.py` +34/-3; `tests/test_new_features.py` +2/-2; `tests/test_second_entrance.py` +25/-1; `tests/test_suites.py` +55/-0

**Definitions added or changed (excerpt):** `src/constraints.py`: `class BedroomProportions`; `src/constraints.py`: `def check`; `src/dense_placement.py`: `def bedroom_ratio_ok`; `src/dense_placement.py`: `def _ratio_shapes`; `src/dense_placement.py`: `def kinds_for`; `src/dense_placement.py`: `SHAPE_AREA_SLACK = 1.6   # with an rng, shapes up to this multiple of the nearest shape's `; `src/dense_placement.py`: `def bed_dims`; `src/dense_placement.py`: `def bed_shapes_at_least`; `src/dense_placement.py`: `def suite_bath_dims`; `src/multi_floor.py`: `def _generate_building`; `src/multi_floor.py`: `BUILDING_ATTEMPTS = 4   # tries at choosing a ground-floor staircase every upper floor can`; `src/multi_floor.py`: `def generate_multi_floor_building`; `src/zoning.py`: `def claim`; `src/zoning.py`: `def _bedroom_tile_dims`; `src/zoning.py`: `def _bedroom_ratios_ok`; `src/zoning.py`: `def strips_of`; …

### 19 Oct 10:56 IST — `b3ae014` — Put the ground-floor entrance on the living room; prefer bathrooms on the building edge

ensure_living_side_entrance swaps an entrance tile that touches the kitchen for one
that touches the living room, using tiles with identical edges so nothing else
changes. Bathrooms: the plan choice prefers all bathrooms on the outer ring, suite
bathrooms are placed on the outer side, and a soft validator rule scores the rest.

**Files:** `README.md` +2/-1; `app.py` +2/-0; `src/constraints.py` +14/-0; `src/dense_placement.py` +4/-0; `src/multi_floor.py` +2/-0; `src/zoning.py` +60/-1; `tests/test_corridor_estimate.py` +8/-0; `tests/test_floorplan_constraints.py` +7/-0; `tests/test_new_features.py` +2/-0; `tests/test_second_entrance.py` +49/-0; `tests/test_suites.py` +16/-0

**Definitions added or changed (excerpt):** `src/constraints.py`: `class BathroomsOnEdge`; `src/constraints.py`: `def check`; `src/zoning.py`: `def ensure_living_side_entrance`; `src/zoning.py`: `def same_edges`; `src/zoning.py`: `def _baths_on_edge`; `tests/test_corridor_estimate.py`: `def test_baths_on_edge_helper`; `tests/test_floorplan_constraints.py`: `def test_bathrooms_on_edge_is_a_soft_rule`; `tests/test_second_entrance.py`: `def _entrance_neighbours`; `tests/test_second_entrance.py`: `def test_the_living_room_gets_an_entrance_not_two_at_the_kitchen`; `tests/test_second_entrance.py`: `def test_ensure_living_side_entrance_leaves_a_good_grid_alone_and_never_adds_entrances`; `tests/test_suites.py`: `def test_edge_suites_keep_their_bathroom_on_the_outer_side`

### 20 Oct 23:42 IST — `5c4a8df` — App: stop repeat-avoidance retries once a multi-floor request has used about 20 s

(no message body; see the files and definitions below)

**Files:** `app.py` +4/-1

### 21 Oct 16:07 IST — `9cd73fe` — Grid search hard deadline, supported-range check, wider prebuilt grid cache, handoff notes

Authored between 19 Oct 10:56 and 21 Oct 16:07 (exact times unknown; one commit holds all of it). Items 1-12 were already in the working tree at the start of the 21 Oct session; items 13-18 were made on 21 Oct.
1. `src/zoning.py`: new constant `LIVING_MIN_SHARE = 0.12`; `_share_problems` now counts the living room under that share as a problem (kitchen over cap + bedrooms under minimum + living under minimum).
2. `src/zoning.py`: new `_STRICT_EFFORT = {1: (20, 2, 1), 2: (40, 6, 4), 3: (80, 10, 8)}` (candidates per plan, plans tried, plans without a clean result before giving up); `solve_zoned_with_exact_counts(strict=...)` changed from bool to level 0-3; re-plan loop and the "no clean plan" cut-off read the effort level.
3. `src/zoning.py`: `PlanNotEligible` message now says why ("no clean plan" vs "corridor or share rules broken").
4. `src/zoning.py`: `GRID_CACHE_VERSION` "2026-10-19o" -> "2026-10-21a" (older prebuilt entries are ignored).
5. `src/zoning.py` `choose_shared_grid`: candidate window became a function `window(growth)`; searched at `max_growth`, then again at `max_growth + 6` only if no grid got under the corridor cap; new `tested` and `within_cap` lists; the 35%-larger-area stop now uses `within_cap`.
6. `src/multi_floor.py`: `_level_crowded_floors` with `CROWDED_FLOOR_LOAD = 10`, `HEAVY_SEARCH_LOAD = 9`, helper `_load`; called from `distribute_rooms_across_floors` (moves bedroom-bathroom pairs from the heaviest to the lightest floor).
7. `src/multi_floor.py`: `_generate_building(strict_upper=...)` changed from bool to level 0-3; per-floor strict level lower for light floors.
8. `src/multi_floor.py`: `BUILDING_ATTEMPTS` 4 -> 6 (4 for light buildings), new `BUILDING_TIME_BUDGET = 45.0`; `generate_multi_floor_building` keeps the best building by hard-violation count and regenerates when hard rules are broken; new `_hard_violations`.
9. `src/constraints.py`: new `Requirements.min_living_share = 0.10` and a registered hard rule `LivingMinimum` (`living_minimum`).
10. `src/api.py` and `app.py`: limits tightened (bathroom 10 -> 8, balcony 6 -> 3; app bedroom/bathroom 20 -> 8, kitchen 20 -> 2, balcony 6 -> 3); new rejection when bathrooms exceed 2 x bedrooms (HTTP 422 in the API, error message in the app).
11. `experiments/prebuild_grids.py`: covers 1-8 bedrooms, bathrooms up to min(8, 2 x bedrooms), 1-2 kitchens, 0-3 balconies; requests sorted largest first; `requests()` now returns a list.
12. `data/grid_cache_prebuilt.json`: +2,244 lines (new grid choices at the new version).
13. (21 Oct) `src/zoning.py`: `GRID_SEARCH_TIME_BUDGET` 600 -> 120 s; the time break is now unconditional (was "and feasible"); the widened second window is skipped once time is up.
14. (21 Oct) `experiments/prebuild_grids.py`: grid search called with `time_budget=3600.0`.
15. (21 Oct) `src/zoning.py` `_search_in_child_process` sends `time_budget` in the job; `src/grid_search_cli.py` passes it to `choose_shared_grid`.
16. (21 Oct) `src/multi_floor.py`: `MAX_ROOM_COUNTS` (bed 8, bath 8, kitchen 2, balcony 3) and `_check_supported`, called first in `generate_multi_floor_building`; raises ValueError for floors outside 1-3, counts over the limits, or bathrooms over 2 x bedrooms.
17. Tests: `tests/test_api.py` four new 422 cases; `tests/test_floorplan_constraints.py` `test_living_room_minimum_rule`; `tests/test_new_features.py` new `test_crowded_floors_are_levelled_and_light_buildings_are_not` and `test_building_is_generated_again_while_it_breaks_hard_rules`; three stale tests replaced (old 15% kitchen minimum -> kitchen between 3% and 20% with bedrooms >= 25%; old balcony-area ratio -> balconies placed and living room >= 10%).
18. Docs: `docs/ARCHITECTURE.md` +26 lines (living minimum, bathroom-on-edge, entrance swap, "Crowded buildings" section); `README.md` coverage sentence updated; `docs/HANDOFF.md` created (75 lines).

**Files:** `README.md` +3/-3; `app.py` +7/-4; `data/grid_cache_prebuilt.json` +2648/-44; `docs/ARCHITECTURE.md` +26/-0; `docs/HANDOFF.md` +75/-0; `experiments/prebuild_grids.py` +17/-12; `src/api.py` +4/-2; `src/constraints.py` +15/-0; `src/grid_search_cli.py` +2/-1; `src/multi_floor.py` +83/-12; `src/zoning.py` +68/-42; `tests/test_api.py` +4/-0; `tests/test_floorplan_constraints.py` +8/-0; `tests/test_new_features.py` +51/-37

### 21 Oct 16:11 IST — `21ec884` — Test that unsupported room counts and floor counts are refused

Adds `TestSupportedRange` (6 parametrised cases: 9 bedrooms, 9 bathrooms, 3 kitchens, 4 balconies, bathrooms over 2 per bedroom, 4 floors; each must raise ValueError) to `tests/test_new_features.py`; HANDOFF note updated.

**Files:** `docs/HANDOFF.md` +2/-2; `tests/test_new_features.py` +17/-1

### 21 Oct 16:14 IST — `cc69c67` — Handoff: grid search code review notes

Appends the 'Grid search code review' section to `docs/HANDOFF.md`: cost model of `_evaluate_grid_candidate` / `_grid_quality_floors`; four unmeasured speed-up ideas; warning not to edit `src/zoning.py` while the prebuild runs.

**Files:** `docs/HANDOFF.md` +14/-0

### 21 Oct 18:25 IST — `30197ff` — Add Project Logbook, fine-grained code change log and change overview

Documentation only: adds `docs/PROJECT_LOGBOOK.md`, `docs/CODE_CHANGE_LOG.md` and `docs/CHANGE_OVERVIEW.md`.

**Files:** `docs/CHANGE_OVERVIEW.md` +87/-0; `docs/CODE_CHANGE_LOG.md` +576/-0; `docs/PROJECT_LOGBOOK.md` +326/-0

### 21 Oct 18:35 IST — `0229a7b` — Logbook: completion status and estimated completion

Documentation only: appends section 11 (completion status and estimated completion) to `docs/PROJECT_LOGBOOK.md`.

**Files:** `docs/Nested Wave Function Collapse Enables Large Scale Content Generation Full Paper.pdf` (binary); `docs/PROJECT_LOGBOOK.md` +70/-0

### 21 Oct 23:02 IST — `876845c` — Complete prebuilt grid cache (936 requests); remove stale entries; licence note; handoff update

Data and documentation: `data/grid_cache_prebuilt.json` now holds exactly the 936 current-version (`2026-10-21a`) grid choices (prebuild finished 517 of 517; 344 stale `2026-10-19o` entries removed). Fast suite then: 224 passed, 2 skipped, 0 failed. The licence note in the logbook and overview was corrected (ResPlan data CC BY 4.0, code MIT) and `docs/HANDOFF.md` was updated. NOTE: committed before the fallback-grid sample check, which later found 5 of 14 sampled fallback requests with hard violations (see `docs/HANDOFF.md`).

**Files:** `data/grid_cache_prebuilt.json` +1591/-1347; `docs/CHANGE_OVERVIEW.md` +1/-1; `docs/HANDOFF.md` +6/-0; `docs/PROJECT_LOGBOOK.md` +3/-3

### 23 Oct 22:13 IST — `7ce1ff9` — Refuse the 50 room mixes whose fallback grids broke hard rules

Made 23 Oct after the full check of the 261 fallback-grid requests (`experiments/check_fallback_grids.py`, seed 1): 50 broke a hard rule (49 with two kitchens), so those exact mixes are now refused.
1. `data/unsupported_requests.json` (new): the 50 mixes as [floors, bedrooms, bathrooms, kitchens, balconies].
2. `src/multi_floor.py`: new `unsupported_reason(num_floors, room_counts)` (lazy load of the file; empty set if it is missing) and a call to it at the end of `_check_supported`, so `generate_multi_floor_building` raises ValueError for a refused mix; `import json` added.
3. `src/api.py`: `/generate` returns HTTP 422 with the reason for a refused mix. `app.py`: the same check shows an error and stops.
4. `tests/test_new_features.py`: one more `TestSupportedRange` case (2 floors, 1 bed, 1 bath, 2 kitchens).
5. Data: `results/fallback_check_all_2026-10-23.txt` (all 261 results), `results/fallback_check_2026-10-21.txt` (earlier sample of 14). `docs/HANDOFF.md` rewritten for the decision. Tests before the commit: fast 224 passed, 2 skipped; slow 34 passed.

**Files:** `app.py` +4/-1; `data/unsupported_requests.json` +1/-0; `docs/HANDOFF.md` +131/-86; `experiments/check_fallback_grids.py` +42/-0; `src/api.py` +4/-0; `src/multi_floor.py` +25/-0; `tests/test_new_features.py` +1/-0

**Definitions added or changed (excerpt):** `src/multi_floor.py`: `def unsupported_reason`

### 23 Oct 22:41 IST — `d304b66` — Add schematic-only notice; give building retries a deadline

Made 23 Oct (evening). Two items.
1. "Schematic concept only" notice: `src/visualize.py` new `SCHEMATIC_NOTICE`, drawn by `render_floor_plan` under every figure (so PDFs and API PNGs carry it); `app.py` shows it as an info banner under the title; `src/api.py` `GenerateResponse` has a `notice` field with that text; new test `test_schematic_notice_on_figures_and_api`.
2. Building time budget: `src/multi_floor.py` `_generate_building(deadline=...)` caps each floor's search at its share of the time left (never below the new `MIN_FLOOR_BUDGET = 5.0` s); `generate_multi_floor_building` passes `deadline=started + BUILDING_TIME_BUDGET` for every attempt after the first. A hard cap on the first attempt and on the planner's re-plan loop (`src/zoning.py`) was tried and reverted: it made a supported request (3 floors, 3 bed, 6 bath, 2 kitchens, 2 balconies, seed 1) break 2 hard rules.
Tests: full suite 258 passed, 2 skipped before the commit (the new test passed alone).

**Files:** `app.py` +2/-1; `docs/HANDOFF.md` +9/-1; `src/api.py` +2/-0; `src/multi_floor.py` +11/-3; `src/visualize.py` +4/-0; `tests/test_new_features.py` +13/-0

**Definitions added or changed (excerpt):** `src/multi_floor.py`: `BUILDING_TIME_BUDGET = 45.0   # seconds: no new attempt starts after this, and a retry's f`; `src/multi_floor.py`: `MIN_FLOOR_BUDGET = 5.0   # seconds: the least search time a floor gets, even when a retry `; `src/visualize.py`: `SCHEMATIC_NOTICE = "Schematic concept layout only - not building-code compliant."`; `tests/test_new_features.py`: `def test_schematic_notice_on_figures_and_api`

### 13 Dec 10:48 IST — `191ee5c` — Add Phase 1 deliverables (October 2026 numbers, frozen)

Project report (54 pages) and diary, research paper draft (10 pages), literature
survey and its copies, final-review deck, presentation guide, video brief and
explainer. These keep the October numbers on purpose (886 supported requests,
50 refused, N-WFC about 2x slower, 258 tests); later work is reported as
Phase 2 (docs/PHASES.md).

**Files:** `docs/GEMINI_VIDEO_BRIEF.md` +72/-0; `docs/NWFC_Presentation_Explained.pdf` (binary); `docs/NWFC_Project_Presentation.pdf` (binary); `docs/NWFC_Project_Presentation.pptx` (binary); `docs/PRESENTATION_GUIDE.md` +537/-0

### 13 Dec 10:48 IST — `0484653` — Phase 2: timed generation, themes, exports, whole-space evaluation, Phase 2 reports

Application and library: five Wada colour themes; session-state plan, SVG/JSON/PDF
export, share codes, nearest-supported-mix hints, compare view; generation always
within 60 s with a worker pool and a record that never repeats a layout; one doorway
per room; corridor labels on a cell of their own room; API pool that kills a task
past its deadline and shares workers between requests (src/killable_pool.py).

Evaluation: benchmarks re-run with larger trial counts; every supported request run
through the app's path twice (results/FULL_SPACE.md); 42 more room mixes refused
(92 refused, 844 supported); scorer on/off over 60 seeds; room shares; real-browser
and live API checks. Full suite 368 passed, 2 skipped.

Documents: Phase 2 paper and report under phase2/, docs/PHASES.md, FUTURE_WORK.md
(ideas referenced, not implemented), BENCHMARKS, README, architecture, handoff,
logbook, change overview and change log updated.

**Files:** `README.md` +29/-14; `app.py` +588/-369; `data/generated/e1_time_vs_size.csv` +10/-10; `data/generated/e1_time_vs_size.png` (binary); `data/generated/e2_backtracking_rate.png` (binary); `data/generated/e3_solvability.csv` +3/-3; `data/generated/e3_solvability.png` (binary); `data/generated/e4_case_studies.md` +8/-8; `data/generated/e4_case_studies/case_1_seed4000.png` (binary); `data/generated/e4_case_studies/case_2_seed4001.png` (binary); `data/generated/e4_case_studies/case_3_seed4002.png` (binary); `data/generated/e4_case_studies/case_4_seed4003.png` (binary); `data/generated/e4_case_studies/case_5_seed4004.png` (binary); `data/generated/e5_ablation.csv` +2/-2; `data/generated/e5_ablation.png` (binary); `data/unsupported_requests.json` +1/-1; `docs/ARCHITECTURE.md` +25/-0; `docs/BENCHMARKS.md` +148/-141; `docs/CHANGE_OVERVIEW.md` +54/-11; `docs/CODE_CHANGE_LOG.md` +74/-6; `docs/FUTURE_WORK.md` +63/-0; `docs/HANDOFF.md` +145/-70; `docs/PHASES.md` +41/-0; `docs/PROJECT_LOGBOOK.md` +534/-1; …

**Definitions added or changed (excerpt):** `experiments/api_live_check.py`: `URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")`; `experiments/api_live_check.py`: `LIMIT = 55.0`; `experiments/api_live_check.py`: `def check`; `experiments/api_live_check.py`: `def call`; `experiments/api_live_check.py`: `def body`; `experiments/e2e_browser_check.py`: `URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765"`; `experiments/e2e_browser_check.py`: `LIMIT = 60.0`; `experiments/e2e_browser_check.py`: `def check`; `experiments/e2e_browser_check.py`: `def settle`; `experiments/e2e_browser_check.py`: `def no_exception`; `experiments/e2e_browser_check.py`: `def open_app`; `experiments/e2e_browser_check.py`: `def share_code`; `experiments/e2e_browser_check.py`: `def generate`; `experiments/e2e_browser_check.py`: `def exact_counts`; `experiments/e2e_browser_check.py`: `def put`; `experiments/e2e_browser_check.py`: `def set_floors`; …

## Part C — State not in any commit (at time of writing, 25 Oct)

* Uncommitted: `docs/` log files (this file, `PROJECT_LOGBOOK.md`, `HANDOFF.md`, `CHANGE_OVERVIEW.md`), `docs/tools/`, the whole `report/` folder (LaTeX report, preview PDF, diary, helper scripts), the new `paper/` folder (IEEE-format research paper draft, `paper.tex`, `paper.pdf`, `figs/`), `experiments/scorer_ablation.py`, `results/exp_scorer_ablation.csv`, `results/scorer_ablation_2026-10-23.txt`, `results/prebuild_2026-10-21.log`, and the re-run outputs of E1-E5 under `data/generated/` (23 Oct; they overwrite the 25 Aug outputs, which remain in git).
* 25 Oct: project report updated (no source code changed): `report/intro.tex` (prototype application and service section, 886 supported / 50 refused, retry budget, E1-E5 re-run and scorer on/off results, room shares, conclusion and future work), `report/abstract.tex`, new `report/Appendix.tex` (timeline, application screenshots in `report/figs/app/`, publication details, department page `report/figs/dept_page.pdf`), `report/Main.tex` (pdfpages, xcolor table option, etoolbox, smaller list spacing so no page is over 40% blank), `report/abbrevations.tex`; `report/Main_preview.pdf` rebuilt. Later on 25 Oct: Chapter 2 rewritten from the seven survey papers, Scope section added to Chapter 1, references 9-12 added (`report/bibilo.tex`), lists and abbreviations each on a new page (`report/Main.tex`); 52 pages. Then the ten floor-plan figures were moved from Chapter 4 to Appendix B (`report/intro.tex`, `report/Appendix.tex`); 53 pages.
* 25 Oct: PRIORITY CONCERN recorded, no code changed: random generation (exact counts off) has no macro-zoning; evidence image `docs/media/random_generation_no_macrozoning_2026-10-25.png`; see `PROJECT_LOGBOOK.md` 13.21 and `HANDOFF.md` section 5 item 0.
* 25 Oct (evening): FIXED random mode, uncommitted. `app.py`: the 'Plan size' slider and the plain `solve_nwfc` path are no longer reachable; with 'Control exact room counts' off, new `draw_random_request(rng)` draws floors (1-3) and supported room counts from the seed (bedrooms from `2*floors-1` to 6, bathrooms up to 5, one kitchen, 0-2 balconies on upper floors, refused mixes skipped) and sends them through the same macro-planner paths as exact mode. The drawn request is shown to the user. Checks: 8 seeds through the real app (Streamlit AppTest) with no errors; 70 drawn requests through `generate_multi_floor_building` and the independent validator: first 20 seeds had 3 with hard violations (all 1-2 bedrooms on 2-3 floors), after the bedroom floor was added 50 of 50 clean; fast suite 224 passed, 2 skipped.
* `data/grid_cache.json` (runtime cache) is updated by any live generation that needed a fresh grid search.
* Temporary scripts from the session scratchpad are gone; the useful ones were saved as `experiments/check_fallback_grids.py`, `experiments/scorer_ablation.py` and `report/tools/measure_blank_space.py`.
* Pending work (ranked) is in `PROJECT_LOGBOOK.md` section 13.5 and `HANDOFF.md` section 5; each item, when started or finished, gets a CUSTOM entry in this script and a re-run.
* 25 Oct: project diary updated; 20-slide presentation `docs/NWFC_Project_Presentation.pptx` added (uncommitted).
* 26 Oct: `docs/PRESENTATION_GUIDE.md` added (uncommitted); slide 3 of the presentation captioned.
* 26 Oct: project title changed in report and diary (uncommitted); see logbook 13.26.
* 26 Oct: N-WFC slowdown fix investigated, not implemented (TODO in logbook 13.27).
* 26 Oct: presentation re-edited (methodology, architecture, tech stack, pipeline slides; 20 slides) and guide renumbered (uncommitted).
* 26 Oct: `app.py` fixes (downloads keep plans, history for all runs, independent rule check, refused mixes disabled up front, time estimate); streamlit>=1.43 (uncommitted).
* 26 Oct: `app.py` retries another seed after a failed Random-seed run; `multi_floor.py` failure message states real attempts and budget (uncommitted).
* 26 Oct: presentation explainer PDF, deck PDF and Gemini video brief added in docs/ (uncommitted).
* 26 Oct: deck restructured to the final-review outline; explainer, deck PDF, Gemini brief rebuilt (uncommitted).
* 26 Oct: explainer PDF rewritten in detail (43 pages) (uncommitted).
* 8 Dec: `src/nwfc.py` `_weighted_shuffle` is now a lazy generator; new tests in `tests/test_nwfc.py`; `tests/test_contradictions.py` seed re-pinned 28 -> 61; "90 tiles" fixed in `experiments/e3_solvability.py`, `e5_ablation.py`; E1-E5, benchmarks and scorer test re-run (`data/generated/`, `results/`); `survey/survey_ijera_reworded.tex`/`.pdf` added; 262 passed, 2 skipped; cache check 0 to build; logbook 13.35 (uncommitted).
* 8 Dec: open questions for the user recorded in logbook 13.36 and HANDOFF section 3d (no code changed).
* 8 Dec (later): `app.py` best-of-N slider and candidate table; `src/service.py` `report_rank_key`; new `src/door_trim.py` and its call in `src/multi_floor.py` and `app.py`; `src/constraints.py` `OneDoorPerRoom` redefined; `src/zoning.py` and `src/multi_floor.py` corridor preference for upper floors (`align_corridors`); tests: `tests/test_door_trim.py`, additions to `tests/test_service.py` and `tests/test_floorplan_constraints.py`; 269 passed, 2 skipped (uncommitted). Logbook 13.37.
* 8 Dec (end of session): work left, ideas and decisions to take recorded in logbook 13.38 and HANDOFF section 3f; HANDOFF test count and section 5 updated (no code changed).
* 12 Dec: five Wada colour themes for the app (three dark, two light, dark default): new `src/themes.py`, `.streamlit/config.toml`, `tests/test_themes.py` (24 tests); `app.py` theme picker (fragment), themed tables instead of `st.dataframe`/`st.json`; `src/visualize.py` `render_floor_plan(palette=...)` with text and line scaling for on-screen figures (default output unchanged); `tests/test_service.py` reads the themed table. Fast suite 256 passed, 2 skipped; checked in headless Chromium (uncommitted). Logbook 13.39.
* 12 Dec (later): ideas 1-7: the app keeps its result in session state and redraws it on any widget change (`app.py`, theme picker no longer a fragment, keyed widgets, cached figure/PDF/SVG/JSON bytes); new `src/sharecode.py` (share codes and `?code=` links), `src/suggest.py` (refusal reason and nearest supported mixes), `src/exports.py` (SVG, JSON); compare view for best-of-N, room areas (`render_floor_plan(tile_size_m=...)`); code blocks themed (`src/themes.py`); `experiments/reproducibility_table.py`, `results/reproducibility_table.csv`, `docs/REPRODUCIBILITY.md`; new tests `test_sharecode.py`, `test_suggest.py`, `test_exports.py`, `test_app_state.py`, `test_reproducibility_table.py` (uncommitted). Full suite (fast and slow) 339 passed, 2 skipped on 12 Dec (the run began before one assertion in `tests/test_suggest.py` was tightened to all 50 refused mixes; that file was re-run and passes)
* 12 Dec (later still): generation within 60 s and no repeated layouts: new `src/timed_generation.py` (worker pool, deadline, layout record), `src/single_floor.py`; `app.py` runs generation through them (deadline from the click, figure cap, downloads built on click); `src/multi_floor.py` `grid_is_cached` and `plan_shared_grid(time_budget=)`; `src/service.py` and `src/api.py` deadline (`NWFC_API_TIME_LIMIT_SECONDS`); `tests/conftest.py`, `tests/test_timed_generation.py`, two AppTests, one API test; docs/ARCHITECTURE.md section added. Full suite (fast and slow) 359 passed, 2 skipped on 12 Dec (uncommitted).
* 12 Dec (later again): room labels sit on a cell of their own room (`src/visualize.py` `_label_cell`; two tests in `tests/test_exports.py`); more variety by a longer macro-plan shortlist was tried, measured and removed again (logbook 13.42). Fast suite 324 passed, 2 skipped; full suite 361 passed, 2 skipped (uncommitted).
* 12 Dec (last): benchmarks B, C, E, versions and the scorer on/off re-run on the current code; `docs/BENCHMARKS.md` rewritten from `results/TABLES.md`; README, `paper/paper.tex`, `report/intro.tex`, `report/abstract.tex` and their figures updated to the new numbers (no generator code changed). *Logbook section 13.43.*
* 13 Dec: working software, performance and research evaluation completed (logbook 13.44): new `src/killable_pool.py` (`KillableExecutor`: spawned workers, a task past its deadline is stopped by killing its worker, waiting tasks served round-robin per request) used by `src/api.py`, with `src/service.py` passing a deadline and a group per request; `tests/test_killable_pool.py` (6) and `tests/test_api.py` (1 added); `src/timed_generation.py`: reported novelty now measured against the shown record and the layouts returned, not against discarded candidates; `data/unsupported_requests.json` grows from 50 to 92 refused mixes (`src/multi_floor.py` message and docstring; `tests/test_suggest.py`, `tests/test_app_state.py` follow); new `experiments/e2e_browser_check.py`, `experiments/api_live_check.py`, `experiments/full_space_sweep.py`, `experiments/room_shares.py`, `docs/FUTURE_WORK.md`, `results/FULL_SPACE.md` and sweep CSVs; `experiments/benchmarks.py --scale`; benchmarks, tables, README, `docs/BENCHMARKS.md`, paper and report re-run and updated. Fast and slow suite 368 passed, 2 skipped.
* 13 Dec (Phase split): the October documents are Phase 1 and frozen (`report/`, `paper/` restored to their 26 Oct text and figure; survey, deck, guide, brief, explainer and diary untouched); the 13 Dec paper and report are Phase 2 copies in `phase2/paper/` and `phase2/report/`; new `docs/PHASES.md`, logbook 13.45, HANDOFF section 1b. No source code changed.
* 13 Dec (final software changes, logbook 13.46): `src/killable_pool.py` serves the request that has used the least worker time first and preempts a task that hogs a worker (`Preempted`, `hog_seconds`, `starve_seconds`); `src/service.py` `generate_candidates(relax=..., stats=...)` returns the most different non-identical layout when none is far enough, `src/api.py` answers 409 when every layout is identical to one already returned (never a repeat); scope closed: `src/multi_floor.py` (`MAX_LIVING_ROOMS_ONE_FLOOR`, six-field refusal entries), `src/suggest.py`, `src/sharecode.py` (at least one bedroom, bathroom and kitchen; one-floor living rooms 1 to 4), `src/api.py` (`bathroom` and `kitchen` at least 1), `app.py` (input minimums; the "Auto-sized grid" caption reads the cached grid instead of running a grid search on the page thread); `data/unsupported_requests.json` 99 entries (7 six-field living-room mixes added); tests added for each (`tests/test_killable_pool.py`, `test_service.py`, `test_api.py`, `test_suggest.py`, `test_sharecode.py`, `test_app_state.py`); new `experiments/collect_phase2.py`, `failure_breakdown.py`, `api_latency.py`, `resource_usage.py`, `appendix_screenshots.py`; `experiments/full_space_sweep.py` (living-room modes), `api_live_check.py` (23 checks), `e2e_browser_check.py` (19 checks); experiment scripts write to `phase2/results/`; fast and slow suite 386 passed, 2 skipped; pre-November files restored (`README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md`, `results/`), Phase 2 copies in `phase2/docs/` and `phase2/results/`.
* 13 Dec (end of session, logbook 13.47): no code changed. The session is summarised in one entry (topics discussed, current status, failed tasks and their fixes, rework list, pending work, data and decisions needed from the user) and in HANDOFF section 3m and the change overview.
* This file is generated: re-run `python3 docs/tools/make_code_change_log.py` from the project root after new commits.
