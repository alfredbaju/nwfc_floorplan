# Project Logbook — N-WFC Architectural Floor-Plan Generator

**Period covered:** 10 Jul 2026 → 21 Oct 2026 (all times **IST, UTC+5:30**)
**Project:** Final-year project generalizing Nested Wave Function Collapse (Nie, Zheng, Zhuang & Togelius, *IEEE Trans. Games*, 2024) from game tiles to architectural floor plans.
**Companion files:** `CODE_CHANGE_LOG.md` (fine-grained code changes) and `CHANGE_OVERVIEW.md` (summary of changes, with line references into this file).
**Left out by request:** the handover document and its install/run/next-task material.

---

## 0. How to read this log

| Period | Source | Timestamp precision |
|---|---|---|
| 10 Jul – 14 Sep | Message timestamps in saved transcripts (converted from UTC to IST) | To the minute |
| 14 Sep – 5 Oct | Screenshot filenames and file times (converted from UTC) | Anchors exact; entries between them in true order, approximately timed |
| 5 Oct – 17 Oct | Sandbox file times (converted) | Day level |
| 17 Oct – 21 Oct | **Git commit history** and this project's own session notes | To the minute (git records IST) |

* Original log times were UTC; every time here has been converted to IST (+5 h 30 min), so some entries move to the next calendar day.
* **⚠** marks a statement later shown to be wrong or misleading.
* The sandbox was reset on 13 Aug, 27 Aug and about 5 Oct; each reset lost uncommitted work, so part of the early history is reconstructed from saved outputs. **Nothing before 17 Oct exists as code history** — those entries come from the original log and cannot be checked against commits.

---

## 1. Initialization of the idea

* **Origin (10 Jul 22:42).** The base paper and a self-written guide were supplied with the request for a complete breakthrough of the paper and a plan. The domain chosen was **floor-plan generation** (over cultural-motif generation).
* **Core idea.** N-WFC splits a large tile grid into small subgrids, solves each independently, and stitches them in a diagonal order, turning an exponential problem into a polynomial one — provided the tile set is *subcomplete* (a valid tile always exists at every subgrid boundary). The project asks whether this carries over to floor plans, where correctness also means sensible room adjacency and reachability from the entrance.
* **Research questions (from the proposal).** (1) Does N-WFC keep polynomial time and no exterior backtracking in this domain? (2) Can a subcomplete tile set be designed for floor plans? (3) Which functional adjacency rules can be extracted from real plans?
* **Experiments planned:** E1 time vs size, E2 backtracking rate, E3 solvability, E4 qualitative case studies, E5 constraint/tileset ablation.

## 2. Tasks envisioned

1. Reproduce the paper's baseline WFC and N-WFC.
2. Design a floor-plan tile set and a **two-layer constraint system** (Layer 1 geometric edge matching; Layer 2 functional room-type compatibility).
3. Build a validity checker (structure, reachability, constraint satisfaction) and a renderer.
4. Run E1–E5.
5. Learn adjacency statistics from the ResPlan dataset (17,000 plans).
6. Add user-controlled room counts, multi-floor buildings and a web application.
7. Make plans architecturally sensible (rules for entrances, doors, kitchen, balconies, proportions).

## 3. Initial draft (July)

| Time (IST) | Output |
|---|---|
| 10 Jul 22:43 | `NWFC_Project_Guide.md`: paper breakdown (why WFC is exponential, I-WFC, diagonal exterior process, complete/subcomplete tile sets, the three guaranteed properties: infinite, aperiodic, deterministic) plus build roadmap |
| 12 Jul 19:05 | Environment advice for an immutable Linux host: isolated Fedora container, editor via Flatpak, Python virtual environment, folder scaffold |
| 12 Jul 21:33–12 Jul 21:34 | README, tile design document, first tileset (16 tiles; bedroom, bathroom, kitchen, living, corridor, entrance, exterior). **Design decision:** Layer 1 = edge codes (wall, door, open, corridor); Layer 2 = a room-type compatibility table (e.g. no bedroom-to-bedroom door) |
| 12 Jul 19:43 | Git: "Initial project scaffold" (empty files only: README and experiment stubs) |
| 17 Jul 08:50 | 8-page project proposal (Word): objectives, reused vs original parts, architecture, dataset plan, E1–E5, timeline, risks |
| 20 Jul 22:04 | Five real floor-plan PDFs supplied. **Decision:** keep annotations as abstract room-adjacency topology (one drawing carries a no-reproduction notice); use licensed datasets for anything submitted |
| 20 Jul 22:07 | First annotation into a 4×4 topological grid. Findings: bathrooms reached only through the corridor; kitchen–living joined by an open archway |
| 20 Jul 22:54–21 Jul 08:19 | Extended abstract (~830 words); results written around pilot findings, not invented numbers |
| 21 Jul 16:56 | Proposal presentation, 8 slides |
| 23 Jul 18:51 | Concept answers: "infinity" means the algorithm never gets stuck as scale grows (a house has a fixed footprint, so the real deliverable is arbitrary-size, diverse, valid plans); a graph model fits learning Layer 2; end product later settled as a web application |

---

## 4. Chronological log

### Phase 1 — Core engine (26 Jul – 8 Aug)

* 26 Jul 20:00 Tileset loader and **baseline WFC** written. First 4×4 result solved with no restarts but dominated by exterior tiles.
* 5 Aug 09:51 **N-WFC** written. Three real bugs fixed:
  1. *Tileset not subcomplete* (met two of four conditions; same-axis 11/16, corners 8/16) → tiles generated to fill the gaps: **16 → 58**.
  2. *Weak search* (random restarts) → chronological backtracking.
  3. *Entrance edge code leaked* into neighbouring subgrids → entrance became a semantic property on plain wall edges.
  Result: **150/150** stress runs, exterior process never revisiting an accepted subgrid (the determinism guarantee holding empirically).
* 5–6 Aug: install friction (package typo `mathplotlib`; missing path).
* 7 Aug 00:13 **Validity checker** written (structure, reachability, Layer-2 satisfaction).
* 8 Aug 23:12 Renderer written. Measured: **1 of 30** plans fully reachable; constraint satisfaction 88.5%. **ResPlan** located as a data source.

### Phase 2 — First quality problem (8–14 Aug)

* 13 Aug 15:42 Demo plan mostly corridor. Added Layer-2 propagation and **tile weighting**. A sandbox reset erased the edits; rebuilt 14 Aug 00:34.
* 14 Aug 00:34 **Key diagnosis:** local pairwise constraints cannot express global layout sense → **hierarchical macro-zoning** idea (decide room types per region before tile detail).
* 14 Aug 08:59 Review presentation plus a plan for a learned scorer (not reinforcement learning; sequenced after E1–E5).

### Phase 3 — Experiments E1–E5 (14–25 Aug)

* 14 Aug 09:15 Harness for E1–E3; 25 Aug 10:08 E4, E5 and summary (no activity 15–24 Aug).
* **Results (against the 25 Aug code):** E1 crossover near 19×19–25×25, ~1.6× faster at 2,116 cells; E2 zero internal backtracking, exterior backtracking small but growing (0.67/run at 37×37); E3 success 65% → 95% with the subcomplete set, constraint satisfaction 53.3% → 100% with Layer 2; E5: once Layer 2 is on, subcompleteness stops mattering and N-WFC (75%) is *less* reliable than plain WFC (100%).
* **Central finding: reachability 0% in every condition** — a global property cannot be guaranteed by local constraints.
* **⚠** These numbers predate zoning, repair and multi-floor; a re-run against the current pipeline is still pending.

### Phase 4 — Learned heuristic and ResPlan (25–26 Aug)

* 25 Aug 21:54 Graph utilities, a pure-NumPy two-layer scorer (deliberately not a full GNN), training script: 77.8% on 9 held-out examples.
* 26 Aug 03:01 ResPlan loader. 500 plans → 97.0%; full 17,000 → **98.9%** (26 Aug 09:13). Noted at the time: with seven room types this is effectively a learned lookup table, not deep layout understanding.
* **⚠** The dataset licence is recorded inconsistently (CC BY 4.0 in one note, MIT in another).

### Phase 5 — Repair, application, macro-zoning, multi-floor (27–30 Aug)

* 27 Aug 10:55 Connectivity **repair** module. Reset on 27 Aug 17:26 wiped entrance-tile variants (345 tiles remained).
* 27 Aug 22:29 Requests: user-chosen room counts; an end product. 28 Aug 11:44 **Streamlit app** begun.
* 29 Aug 19:36 **Zoning module created** (first macro planner). 29 Aug 22:09 Wall gaps traced to corridor/open edges between non-corridor rooms → Layer 2 tightened (dense success dipped to 30%, then recovered); wall cleanup added; **tileset 710 tiles**.
* 29 Aug 23:01 User rules: entrance on a border opening into the living room; **area-share table** (living 15–22%, kitchen 7–12%, master bedroom 12–16%, other bedrooms 9–13%, bathrooms 3–6%, circulation 8–15%, stairs 3–6%, balcony 3–8%); up to three floors with staircases. Multi-floor module 29 Aug 23:10.
* 30 Aug 10:08 Totals apply across all floors; one living room per floor; doors only room-to-corridor; door module 30 Aug 10:12.
* 30 Aug morning run of fixes: door highlighting, gaps, duplicate entrance, kitchen/living open paths, kitchen on the edge, bathroom ≤ 50% of bedroom and always bedroom-adjacent, 5+ bedrooms.
* 30 Aug 20:18 Corridors split / entrance detached from living room. **Root cause:** pipeline order (border placement ran before connection enforcement). Order corrected.
* 30 Aug 20:52 "Final looks fairly well." Requests: stronger doors/walls, balcony, second entrance near kitchen.

### Phase 6 — Rule hardening (30 Aug – 7 Sep)

* 31 Aug 19:24 Tests for balcony, second entrance, kitchen isolation; balconies only on upper floors (31 Aug 20:44).
* 1 Sep 19:09–2 Sep 01:10 Larger balconies when floors have few bedrooms or the corridor exceeds 30%; **PDF download**; generation took 78 s, target 10 s.
* 2 Sep 18:41 Status: ~4,500 source lines, 85 tests, tileset 1,968 tiles. Two "honest gaps" named (second entrance direct only ~80%; 5+ bedroom reliability) — foreshadowing Phase 7.
* 4 Sep 18:00 **Rule set v2 (user):** corridor ≤ 20%; balcony = living area; bedrooms/bathrooms identical in size per floor; kitchen ≥ 15% with second entrance adjacent; kitchen and stairs on the edge.
* 5 Sep 11:33 Bathroom ≤ 40% of bedroom. 5 Sep 15:34 **Rule set v3 (user):** every bathroom adjacent to a bedroom; bathroom width equals bedroom width or length; clean rectangles or L-shapes only; generation over a minute too slow.
* 6 Sep 18:59–7 Sep 00:53 "Vertical tile pieces with zero appeal"; no kitchen generated; generation 100 s then **144 s**.
* 7 Sep 19:26–7 Sep 20:04 5 bed/5 bath requested but rooms missing; same-type rooms must never join; "generation keeps on failing".

### Phase 7 — Room shape and reliability crisis (5–13 Sep)

* **Footprint rewrite:** prefer a solid near-square rectangle, then an L-shape, then free-form growth; rooms claim exact rectangles.
* 13 Sep 00:58 Bedroom width ≥ 30% of length. 13 Sep 19:39 Bathroom width logic found mathematically flawed (factor pairs rarely match a much larger bedroom); rewritten to force a shared dimension.
* 13 Sep 20:37 **Count failure:** 5 bed/5 bath/2 balcony produced 3 bedrooms. The macro plan had three groups but the solved tile grid merged them (a 1-cell gap bleeds together). **Decision:** 2-cell separation buffer between same-type rooms.
* Other: kitchen/stairs placed earlier; entrance-adjacent living room restored; retry cut-off bug; **hard ceiling of 6 subgrids** per bedroom/bathroom.
* 13 Sep 22:03 **Target set:** 6 bedrooms + 7 bathrooms; baseline **0 of 5** correct (86% rooms, 14% corridor).

### Phase 8 — Strategic reset (13–14 Sep)

* 13 Sep 23:45 Diagnosis: placement is greedy, one room at a time, with no global view. **Proposal: reserve separated, correctly sized slots first.**
* 14 Sep 00:54 User's suggestion adopted: build it **as an isolated module** behind one switch.
* 14 Sep 00:57 Does this contradict the aims? No — two layers remain: the zoning layer (project's own) and the unchanged N-WFC tile solver.
* 14 Sep 01:00 Request to obey national laws/ratios/trends. Ratios and soft preferences: feasible; heuristics for architecture: feasible; **legal compliance: not promised**. Scope fixed: schematic concept only.
* 14 Sep 01:31 `dense_placement.py` created. Iterations: stacked blocks used ~2.6× space; shelf-packing ~1.4–2×; discovery that **73% of reserved area was buffer**; final version bundles each bedroom with its bathroom into a **suite**.
* Isolated results: counts 6/6, bathroom adjacent 6/6, width equal 18/18, second entrance reaching kitchen 5/6, full 6+7 target 6/6, overhead 1.14–2×.
* 14 Sep 20:41 Go-ahead given.

### Phase 9 — Integration and architectural-quality work (14–17 Sep)

* 14 Sep 21:12–14 Sep 22:25 **Integration.** Trigger lowered to bed+bath ≥ 6 (per-floor split). Two bugs found by the real pipeline: staircase collides with reserved layout (packer routes around occupied cells); grid-shape mismatch (one-column margin). **Result: 6+7 target 6/6 in 1.2–2.0 s** (before ~10–25% in 20–40+ s).
* Quality checks: exterior-wall access near-perfect; kitchen–living adjacency 1/8 → 6/8 (**later reversed by the user**); bedroom-as-through-path rare (1/24).
* Vertical bathroom stacking measured 1/8; two attempts failed and were reverted. **⚠** A regression first blamed on the attempt was pre-existing (upper floors).
* Upper-floor adjacency: ground 8/8 vs upper 2/8; cause was the corridor spine claiming the bathroom's cell. **Fix:** reserve the suite before the spine for floors with ≤ 2 bedrooms → **25% → 75%**.
* 17 Sep 13:19 `PROJECT_STATUS.md` (judgement estimate "~72%").

### Phase 10 — Sizing rewrites and root-cause hunts (17 Sep)

* 17 Sep 15:02 App crash: `dense_placement` never copied into the user's project; also explained "can't select more than a few rooms".
* 17 Sep 15:06 Corridor 58.9%: the dense path never enforced a cap. Growth loop added; early versions let the living room balloon to 19, 30, then **52 cells ⚠** before being caught.
* Ratios confirmed: corridor ≤ 20%, kitchen ≥ 15%, bathroom ≤ 40% of bedroom, bedroom width ≥ 30% of length, ceiling 6, padding 45%. Kitchen–living preference reversed. User then asked corridor ~10% with excess to bedrooms/living (or bedrooms/balconies on balcony floors); an old relaxation raising the cap to 38% for dense requests was found and removed.
* 17 Sep 19:39–17 Sep 19:45 **Real-app corridor was 60.5% — root cause:** sizing re-derived for the function's own grid while multi-floor passes a larger shared grid. Fixed by re-validating against the grid actually used → **8.5–15.3%**.
* 17 Sep 21:39 New rules: bedrooms exactly 50% of a floor; kitchen = living (living slightly larger); kitchen not between bedrooms, on the edge, opposite living. Normal path bedrooms 48–50%; dense path best reachable ~27%.
* **⚠ Mistake:** a scripted line-number edit deleted the whole dense branch (regression 0/6); restored, 6/6 re-confirmed.
* Finding: at high density kitchen + living take 52.3% of a floor (30.6% normal) — equal-size and apart conflict geometrically; the user was asked which rule yields.

### Phase 11 — Kitchen, living-room, balcony campaign (17–24 Sep)

* User supplied a building-code-style rule list. Classified: proportions and zoning actionable; metres-per-cell and structural/plumbing out of scope.
* Proportion rule 1:1.2–1.5: gain modest (bedrooms 9/24 → 8/24 off-ratio; living 1/8 → 2/8).
* Ground-floor-only kitchen/living implemented → 7 test failures (3 caused). **User: "if this causes so much issue, avoid it."** Reverted. This exposed 4 pre-existing failures (2 stale assertions, 1 second-entrance rate, 1 balcony generation).
* 22 Sep 10:17 4.5 s generation "very impressive". Staircase is a placeholder volume only (no run/landing/riser modelled). A balcony-dominance rewrite caused a **severe regression** and was fully reverted.
* 22 Sep 17:42 30% living cap added in one sizing function; no change in the app. **⚠** Residual kitchen boxing later called an "inherent geometric limit" — later disproved.
* 22 Sep 18:40 "No changes have been brought." **Root cause:** the cap existed in one sizing function, not in the second (re-validation) one. Cap added there → living room **23.7–31.6%** (from over 50%).
* 22 Sep 22:12 Balcony on edges: edge-strip grower (0 of 16 balconies deeper than one cell). "Keeps loading": the search used its whole time budget every run; multiplier 5 → 2 (dense generation 8/8 in ≤ 3.5 s). Dense + balcony failures traced to Layer 2 being **on in the app but off in isolated tests**; capping living + balcony: **2/6 → 5/6**; two balconies at high density 0/4.

### Phase 12 — Environment reset and planner overhaul (5–6 Oct)

* 6 Oct 01:40 Screenshots: kitchen 2.9%, corridor 26.1% / 39.8%, small separated upper-floor bedrooms. The project was restored from shipped files (70 core tests re-confirmed).
* Scenario 5 bed, 5 bath, 1 kitchen, 1 living, 2 balconies, 2 floors: planned kitchen 16 cells, delivered 12/12/1; kitchen touched a bedroom/bathroom in 17/20 plans; floor-2 corridor up to 59.4%.
* **Candidate planner built (local):** plan scoring with best-of-N; kitchen as a reserved corner rectangle with a corridor ring; feasible sizing (shrink flexible rooms until a probe places them); larger bedrooms on 1–2 bedroom floors. Macro results (20 seeds): kitchen touching 17/20 → **0/20**; floor-1 corridor 26% → ~17%; floor-2 40–59% → ~11%.
* Full pipeline then collapsed (5 of 6 seeds failed on floor 2, ~48 s each; tile solve 0/14 on floor 2). Nothing shipped.

### Phase 13 — Candidate evaluation (17 Oct)

* The working solver copy contained a **door look-ahead** (remove door tiles on a shared edge when the neighbouring subgrid's planned room type cannot take one) whose origin was not recorded. Effect: floor-2 tile solve **0/14 → 14/14**; full pipeline **6/6 in 1.7–4.3 s**; kitchen never touching bed/bath (0/6); floor-1 corridor 16.6%, kitchen 17.3%; floor-2 corridor 12.3%, bedrooms 36.6%, balcony 20.1%, living 19.9%.
* A test-summary count error (five failures listed, seven named) was caught; a one-CPU sandbox had distorted parallel timing.
* **Learned-heuristic review:** the scorer only scales tile weights; no test touches it; no on/off experiment was ever run; in zoned mode room types are fixed by the macro plan, so its reach is probably small (inference). It is on by default in the app when its model file exists. Recommendation: freeze training, run an ablation, compare with a pair-frequency table; if keeping a learned part, use ResPlan statistics to rank macro plans.

### Phase 14 — Repository, rules and validation (17–19 Oct, **from git**)

*Update to Phase 13: git shows the candidate files applied to `src/` on 17 Oct 23:20 (regression matrix 0/64 failures), so the candidate is no longer "unshipped".*

| Time (IST) | Commit | Change |
|---|---|---|
| 12 Jul 19:43 | 54f0360 | Empty scaffold |
| 17 Oct 22:52 | 94a3619 | First real commit: the shipped state (app, tests, ResPlan data, scorer, E1–E5 outputs) |
| 17 Oct 22:52 | c9c4c2c | Candidate files, patch and eval scripts added, marked unvalidated |
| 17 Oct 23:20 | 6a71f26 | Candidate zoning, N-WFC and WFC core applied; 0/64 failures in the regression matrix |
| 17 Oct 23:45 | 52fd052 | Living room made a solid rectangle; corridor kept in one piece; exact counts; dense floors get a larger grid. 8 scenarios × 8 seeds: 0 failures |
| 18 Oct 00:34 | 44a7a93 | Living room on the building edge, surplus corridor grown into it (≤ 30%); clean plan required on every floor. 160 buildings: 0 failures |
| 18 Oct 04:04 | 4516cb9 | Staircase placed first with a corridor ring; bedroom+bathroom **suites** (flush, identical bathrooms); full acceptance rule set; grid grown until rules are satisfiable; boundary ownership by room priority; solver per-attempt cap 7 s → 4 s |
| 18 Oct 11:06 | 781a263 | Corridor-share estimator and trimming; **one shared grid chosen for all floors** (parallel search, cached to disk) |
| 18 Oct 11:08 | 6fae67d | Housekeeping: real requirements (the list named a nonexistent package), pytest config, CI, README, reproducibility tests |
| 18 Oct 11:16 | bf8701b | **FloorPlan model and independent validator** (hard/soft rules, 0–100 score); it found a real defect (bedroom missing a corner tile), then fixed |
| 18 Oct 12:12 | 619e6d1 | Benchmark suite; layout-rules switch; layout diversity (3–4 distinct layouts per 20 seeds → 58–75%) |
| 18 Oct 12:46 | 1b50519 | Exact corridor estimate (error 0.00 on 64 floors); acceptance at the real 24% cap; architecture doc |
| 18 Oct 12:55 | eee2ed3 | Parallel ranked generation service, REST API, container image |
| 18 Oct 12:57 | e98624d | Contradiction recording: where, why, backtracks, recovered or not |
| 18 Oct 12:59 | 20870c9 | Generation traces and animated GIFs of WFC and N-WFC |
| 18 Oct 13:01 | 3196878 | Configuration, logging, type hints |
| 18 Oct 13:49 | 5ea181c | Plan choice among all acceptable plans for diversity |
| 18 Oct 14:44 | 1d74169 | **Deterministic grid search** (found when two cold runs gave 9×13 vs 11×8); pool thread join fix (125 s vs 24 s); room counts part of grid probe |
| 18 Oct 15:30 | d4b4cf8, 86440b8 | Benchmark results/report; README update. Shipped code passed the full rule check in 0% of buildings, the current code in 100% (80% for the large 2-floor request); N-WFC measured ~2.0× slower than baseline WFC (advantage is constant memory) |
| 18 Oct 16:58 | f36de86 | Varied suite packing; distinct-layout selection; `diversity.py` |
| 18 Oct 22:46 | 1dc9b91 | Second entrance moved to a corridor cell beside the kitchen (carving the kitchen made plans never clean; a 3-floor request spent 20 s+ and returned no kitchen) |
| 18 Oct 23:45 | cc4c15d | Scatter suites, faster grid search (child process for threaded hosts), **prebuilt grids for 224 requests**, dead code removed |
| 19 Oct 01:57 | 9ac0cfd | Kitchen ≤ 20% and bedrooms ≥ 25% rules; at most two suites per edge; minimum grid of 18 subgrids per main room; app avoids repeating a layout |
| 19 Oct 05:53 | cb446bf | Bedroom proportions 1.25–1.5 enforced in three places; building retries with a derived seed (was ~110 s of re-plans) |
| 19 Oct 10:56 | b3ae014 | Ground-floor entrance on the living room; bathrooms preferred on the outer ring |

### Phase 15 — Grid-search slowness (19–21 Oct)

* **19 Oct 10:56 – 21 Oct 16:07 (exact times unknown).** Uncommitted work later committed in 9cd73fe: minimum living share (12%), floor load levelling for crowded upper floors, strict-mode effort levels, building attempt cap 6 with a 45 s budget, widened grid window, limits 8 bed / 8 bath / 2 kitchen / 3 balcony, grid cache version bumped, prebuilt coverage extended.
* 20 Oct 23:42 (5c4a8df) App stops repeat-avoidance retries once a multi-floor request has used ~20 s.
* **Problem reported:** large room counts took over 300 s. Fast-suite status found on 21 Oct: 223 passed, 2 skipped, 1 failed (prebuilt-grid coverage; four earlier failures had since been fixed).
* **Finding (21 Oct):** the generator itself is fast. The 5 bed / 5 bath / 1 kitchen / 2 balcony / 2 floor request from the 91 s PDF takes 4.5–11 s over 10 seeds. The slow part is the first-time **grid search**; the prebuild log shows the largest requests take 86–315 s each. Only 419 of 936 supported requests had a current-version cached grid.
* 21 Oct 16:07 (9cd73fe): live grid search capped at **120 s** (previously 600 s and only once a feasible grid existed); prebuild passes 3,600 s; unsupported counts rejected up front; handover notes added. 16:11 (21ec884): tests for the range check. 16:14 (cc69c67): grid-search code review notes (plan memo keyed per floor index, batch waiting, 8-worker cap, no sharing between requests; all unmeasured).
* **Prebuild finished (21 Oct, 517 of 517; about 9 hours of compute).** All 936 supported requests now have a current-version cached grid; the 344 stale entries were removed. Of these, 248 searches ended on a fallback grid because none met the corridor target and 13 found no grid with clean plans (counted from the prebuild log). Fast suite: 224 passed, 2 skipped, 0 failed.

---

## 5. Condensed algorithms

**5.1 Baseline WFC.** Every cell holds all tiles → pick the cell with fewest candidates → collapse by tile weight → propagate to neighbours → repeat; restart (later: backtrack) on contradiction.

**5.2 N-WFC.** Split the grid into A×B subgrids of C×C cells with shared edges → solve in diagonal order, each inheriting its top/left edges → solve each with a backtracking WFC (I-WFC) → on failure backtrack outward to an earlier subgrid (exterior backtrack). Subcomplete tile sets make that rare.

**5.3 Two-layer constraints.** Layer 1: neighbouring edge codes must match. Layer 2: a door edge needs a permitted room-type pair; open and corridor edges are limited to sensible pairs.

**5.4 Macro-zoning planner.** Size room types from counts and shares → reserve bedroom/bathroom suites if dense → place the staircase, entrance and living room → grow one connected corridor → place remaining rooms in priority order as rectangles with a same-type buffer → pass the room-type map to the tile solver (each subgrid may only use its room's tiles) → retry with new seeds until actual counts match.

**5.5 Reserved-slot suites.** Bundle each bedroom with its bathroom (flush, one shared dimension) → pack suites against building edges (at most two per edge) with one-cell buffers → route around pinned cells → claim these cells before anything else.

**5.6 Plan acceptance and best-of-N.** Generate many macro plans → reject unclean ones (non-rectangular rooms, split corridor, wrong counts, forbidden contacts) → estimate tile-level shares exactly → accept only under the corridor cap and share rules → pick among acceptable plans at random for diversity.

**5.7 Shared-grid search.** For each candidate grid in ascending area: plan every floor a few times (2 as a screen, then 4), forcing the ground floor's staircase onto upper floors → keep grids with reliably clean plans → stop at the first whose typical corridor share is under target; else take the smallest within one point of the best best-case share. Cached in memory, in `grid_cache.json`, and in the shipped `grid_cache_prebuilt.json`.

**5.8 Multi-floor.** Split counts across floors (one living room per floor, balconies upper floors only, crowded floors levelled) → one shared grid → same staircase position every floor → generate floor by floor; if an upper floor cannot use the staircase, regenerate the building from a derived seed (up to 6 attempts or 45 s).

**5.9 Post-processing order.** Clean cross-room edges → make each room connected → cap entrances → repair connectivity → entrance on the border → room-to-corridor connections → repair → unify corridor → final entrance check → validate.

**5.10 Door look-ahead.** While solving a subgrid, drop door tiles on a shared edge when the neighbouring subgrid's planned room type cannot take a door there.

**5.11 Learned scorer.** Input: candidate room type plus the average of neighbouring types; two-layer network; output scales a tile's weight (never forbids it). Trained on real vs sampled adjacencies from ResPlan.

---

## 6. Ideas introduced

| Date (IST) | Idea | From |
|---|---|---|
| 10 Jul 22:42 | Generalize N-WFC to floor plans | User |
| 12 Jul 21:33 | Two-layer constraints | Assistant |
| 20 Jul 22:04 | Annotate plans as abstract topology | Assistant |
| 14 Aug 00:34 | Tile weighting; hierarchical macro-zoning; learned heuristic | Assistant |
| 25 Aug 21:54 | ResPlan as data source | Assistant / user supplied |
| 27 Aug 22:29 | User-controlled room counts; web application | User |
| 29 Aug 23:01 | Area-share table; up to three floors | User |
| 30 Aug 20:52 | Balcony; second entrance near kitchen | User |
| 5 Sep 15:34 | Bathroom inside the bedroom's footprint; clean rectangles/L-shapes | User |
| 13 Sep 23:45 | Reserved-slot placement | Assistant |
| 14 Sep 00:54 | Build it as an isolated module | User |
| 14 Sep 20:41 | Bedroom+bathroom suites | Assistant |
| 6 Oct 01:40 | Best-of-N scoring; kitchen corner with corridor ring; feasibility sizing | Assistant |
| 18 Oct 11:16 | Independent validator of the finished plan | Assistant |
| 18 Oct 14:44 | Deterministic grid search with a time safety net | Assistant |
| 18 Oct 23:45 | Prebuilt grid cache | Assistant |
| 21 Oct 16:07 | Hard deadline on the live grid search | Assistant |
| 21 Oct | Use ResPlan statistics to rank macro plans instead of tile weights (untested) | Assistant |

## 7. Problems faced

| When (IST) | Problem | Cause | Outcome |
|---|---|---|---|
| 5 Aug | N-WFC failing on subgrids | Tileset met two of four subcompleteness conditions | 16 → 58 tiles |
| 13 Aug, 27 Aug, 5–6 Oct | Work lost | Disposable sandbox | Rebuilt; recurring risk |
| 13 Aug | Corridor-dominated plans | Local constraints cannot express layout | Macro-zoning |
| 25 Aug | Reachability 0% | Global property | Zoning and repair |
| 29 Aug | Wall gaps | Corridor/open edges between non-corridor rooms | Layer 2 tightened |
| 30 Aug | Split corridors, detached entrance | Pipeline step order | Order fixed |
| 1–7 Sep | Generation 78 s → 144 s; failures | Retry loops and budgets | Tuned repeatedly |
| 13 Sep | Fewer bedrooms than requested | Rooms merged at tile level | 2-cell buffer |
| 13 Sep | 6 bed + 7 bath 0–25% reliable | Greedy placement paints into a corner | Reserved-slot suites |
| 14 Sep | Staircase collides with reserved layout | Fixed corner origin | Packer routes around |
| 14–17 Sep | Upper-floor bathroom not by bedroom | Spine claimed the cell first | Suite reserved first |
| 17 Sep | App crash | New file not copied | File supplied |
| 17 Sep | Corridor 60.5% | Sizes tuned for a smaller grid than used | Re-validate on the real grid |
| 17–22 Sep | Living room > 50% | Cap in one sizing function, not the second | Cap in both |
| 22 Sep | App "keeps loading" | Search always used its full budget | Multiplier 5 → 2 |
| 22 Sep | Dense + balcony failing | Layer 2 on in the app, off in tests | Capped sizes 2/6 → 5/6 |
| 5–6 Oct | Kitchen 12/12/1 of 16 cells | Late greedy placement | Candidate reservation |
| 6 Oct | Floor-2 tile solve 0/14 | Unknown then | 14/14 with the look-ahead |
| 18 Oct | Second entrance carved out of the kitchen | Plans never clean | Use a corridor cell beside the kitchen |
| 18 Oct | Grid choice differed between cold runs; 125 s vs 24 s | Timing-dependent rule; pool thread left running | Deterministic search; thread joined |
| 21 Oct | Large requests 91–300 s | First-time grid search, incomplete cache | Deadline, prebuild running |

## 8. Mistakes, reversals and corrections

* **User reversals:** kitchen–living adjacency (reversed 17 Sep); ground-floor-only kitchen/living (dropped after test failures).
* **Assistant errors caught:** whole dense branch deleted by a line-number edit; a no-op edit presented as a change; unbounded living-room growth; a stacking attempt blamed for a pre-existing regression; "inherent geometric limit" claims later overturned; a failure count of five listing seven names.
* **Verification traps:** isolated tests used a different default (Layer 2 off); a seeded call does not reproduce internal seeding; tests omitting the shared grid misrepresent multi-floor behaviour; one-CPU sandboxes distort parallel timings.
* **Stale documents:** the status report's "72%" and its kitchen–living statement are superseded; E1–E5 predate most of the system.

## 9. Metrics trail

| Date | Measurement |
|---|---|
| 8 Aug | N-WFC 150/150; 1/30 reachable; satisfaction 88.5% |
| 25 Aug | E3 65% → 95%; Layer 2 → 100%; reachability 0% |
| 26 Aug | Scorer 77.8% → 97.0% → 98.9% |
| 1–6 Sep | Generation 78 s → > 100 s → 144 s |
| 13–14 Sep | 6+7 target 0/5 → 6/6 in 1.2–2.0 s |
| 17 Sep | Corridor 60.5% → 8.5–15.3%; bedrooms 48–50% normal, ~27% dense |
| 22 Sep | Living 23.7–31.6%; dense ≤ 3.5 s; dense+balcony 2/6 → 5/6 |
| 6 Oct | Kitchen touching bed/bath 17/20 → 0/20; tile solve 0/14 |
| 17 Oct | Look-ahead: tile solve 14/14; pipeline 6/6 in 1.7–4.3 s |
| 18 Oct | Corridor estimate error 0.00 on 64 floors; shipped code 0% rule-clean vs current 100% (80% on the large 2-floor request); N-WFC ~2.0× slower than baseline WFC |
| 18 Oct | Diversity 3–4 distinct layouts per 20 seeds → 58–75% |
| 21 Oct | Fast suite 223 pass / 2 skip / 1 fail; 5-bed 2-floor request 4.5–11 s over 10 seeds; prebuild 112 of 517 done |

## 9b. Source notes and discrepancies

* The original log said the candidate was "unshipped" and its look-ahead change of unknown origin; git shows candidate files applied on 17 Oct 23:20. Origin of the look-ahead change remains unrecorded.
* The original log's "6 Oct 01:23" file stamp in IST is now consistent with the converted screenshot time (5 Oct 20:10 UTC = 6 Oct 01:40 IST).
* Dataset licence: resolved from `data/resplan/README.md` (data CC BY 4.0, code MIT); the earlier inconsistent notes were each partly right.
* The original log's open threads (corridor as one thin network, one door per room, "schematic only" disclaimer, E1–E5 re-run, heuristic ablation) have not been checked against the 17–21 Oct commits except where stated above.

## 10. Open threads

* Finish the prebuild (≈ 5–8 h from 21 Oct 16:08); then `--check`, drop stale 2026-10-19o cache entries, run the full suite, commit the cache.
* Profile and speed up the first-time grid search; bound building attempts to the 45 s budget.
* Re-run E1–E5 against the current pipeline; run the learned-heuristic ablation.
* Unbuilt: one door per room, one thin corridor network across floors, the "schematic only" disclaimer.

---

## 11. Completion status (as of 21 Oct 2026, 18:35 IST)

**These percentages are my judgement, not measurements.** They are based on what the log and the commits show, not on a requirements checklist with weights. The earlier "~72%" (17 Sep status report) is superseded by this table. The project deadline is not recorded anywhere in the log, so no date is compared against it.

### 11.1 What is complete

| Part | Status | Basis |
|---|---|---|
| Baseline WFC and N-WFC engine | **Complete (~95%)** | 150/150 stress runs (5 Aug); candidate solver changes applied 17 Oct |
| Two-layer constraint system | **Complete** | Layer 1 and Layer 2 in use since July/Aug; Layer 2 on by default in the app |
| Independent validator and FloorPlan model | **Complete** | Added 18 Oct; hard rules, soft rules, 0–100 score; tests |
| Renderer, PDF export | **Complete** | Aug–Sep |
| REST API, parallel ranked service, container image | **Complete** | 18 Oct; built and smoke-tested locally; limits enforced 21 Oct |
| Benchmark suite and written benchmark report | **Complete** | 18 Oct (`docs/BENCHMARKS.md`) |
| Reproducibility (same seed, same layout) | **Complete** | Tests added 18 Oct |
| Generation traces / GIFs, contradiction recording | **Complete** | 18 Oct |
| Test suite | **Nearly complete** | 223 pass, 2 skipped, 1 failing only while the grid cache is incomplete (21 Oct) |

### 11.2 What is partly done

| Part | Est. done | What exists | What is missing |
|---|---|---|---|
| Macro planner (zoning) with room-count control | ~85% | Rectangular rooms, one corridor, suites, edge rules, share rules, exact counts, 1–3 floors, up to 8 bed/8 bath/2 kitchen/3 balcony | Corridor as one *thin* network spanning floors; some dense layouts still strain shares (bedrooms ~27% on the dense path as measured in Sep, before later changes) |
| Multi-floor generation | ~85% | Shared grid, aligned staircase, rebuild on failure, load levelling | A building attempt can exceed its 45 s budget |
| Shared-grid search and cache | ~85% | Deterministic search, 120 s live cap, prebuilt cache | Cache **complete** (936 of 936 supported requests); the search itself is slow for uncached requests and has not been optimised |
| Streamlit application | ~90% | Room counts, floors, retry, repeat avoidance, PDF | Not re-tested against the last commits beyond the fast suite |
| Learned scorer (ResPlan) | ~60% | Trained (98.9% on pair plausibility) and wired in by default | Never evaluated on versus off; no test touches it |
| Experiments E1–E5 | ~50% | All five run on 25 Aug | Results predate zoning/repair/multi-floor; re-run against the current pipeline pending. A separate benchmark suite (18 Oct) partly covers the same questions |
| Documentation | ~75% | README, architecture, benchmarks, logbooks | Final report/thesis text reflecting the current system; stale status report |

### 11.3 What is not done

* **One door per room** (soft rule currently reports about half the rooms as not having exactly one door).
* **One thin corridor network** connecting all rooms and stairs across floors.
* **"Schematic only" disclaimer** in the application and outputs.
* **Learned-heuristic ablation** (on vs off vs a plain pair-frequency table).
* **Re-run of E1–E5** on the current system and an updated results write-up.
* Not in scope (stated 13 Sep and 22 Sep): legal/building-code compliance, stair geometry, structural and plumbing modelling.

### 11.4 Overall estimate

| Measure | Estimate |
|---|---|
| Working software (generator, validator, app, API) | **~85–90%** |
| Performance work on first-time requests | **~75%** (cache finishing tonight; search optimisation not started) |
| Research evaluation (E1–E5 on the current system, heuristic ablation) | **~50%** |
| Written report and documentation | **~70%** |
| **Whole project (judgement)** | **~75–80%** |

### 11.5 Estimated completion

Effort is in working sessions of a few hours each; calendar time depends on your availability and on the unknown deadline.

| Remaining item | Estimate |
|---|---|
| Prebuild finishes (255 requests left at ~45–60 s each, observed rate falling as requests get smaller) | **about 3–4 hours from 18:35 IST, roughly 21:30–23:00 on 21 Oct** |
| Then: `--check`, drop stale cache entries, full test run, commit cache | 1 short session |
| Speed up first-time grid search (plan memo, batching, worker cap; needs timing, so after the prebuild) | 1–2 sessions |
| Bound building attempts to the 45 s budget | under 1 session |
| One door per room | 1–2 sessions (risk: may reduce generation reliability) |
| One thin corridor network | 2–3 sessions (highest risk; touches the planner and the solver) |
| "Schematic only" disclaimer | under 1 session |
| E1–E5 re-run and learned-heuristic ablation | 2 sessions plus compute time |
| Final report text and refreshed status | 2–3 sessions |
| **Everything above** | **about 10–14 sessions**; roughly 3–5 if the thin-corridor and one-door items are dropped from scope |

Assumptions: no further sandbox resets, no new rule changes from you, and the prebuild finishing without errors. A new rule request has historically cost one to several sessions each (see section 7).
