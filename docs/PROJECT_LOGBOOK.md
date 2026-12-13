# Project Logbook — N-WFC Architectural Floor-Plan Generator

**Period covered:** 10 Jul 2026 → 24 Oct 2026 (all times **IST, UTC+5:30**)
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

---

## 12. Session update — 21 Oct 2026 evening (IST)

This section supersedes the Phase 15 status lines and the estimates in section 11 where they differ. Full
instructions for a new session are in `docs/HANDOFF.md`.

### 12.1 What happened (approximate times)

| Time (IST) | Event |
|---|---|
| 18:35 | Section 11 (completion status) added to this logbook, commit `0229a7b`. |
| 18:40–19:50 | Project report drafted in LaTeX from the user's template (`report/`); front matter, five chapters, references; first compile verified; layout tuned so no page is more than 35% blank. |
| 19:10 | User details applied: Alfred Joseph Baju, AJC23CS036, guide Ms. Linsa Mathew (Assistant Professor), coordinator Dr. Jacob John. |
| evening | References written from memory were removed at the user's request; replaced by entries from the base paper's own reference list; real title of the base paper added. Dataset licence settled from the ResPlan README (data CC BY 4.0, code MIT). |
| evening | Project diary (23CSD415 Phase I) produced from the supplied format: `report/Project_Diary.pdf`, 3 pages. Roll No. 35. |
| about 22:45 | Grid-cache prebuild finished: 517 of 517 requests, 32,569 s (about 9 h), 936 supported requests cached. |
| 23:02 | Stale cache entries removed (344), cache committed as `876845c`. Fast suite: 224 passed, 2 skipped, 0 failed. |
| after 23:02 | Fallback-grid sample check: 14 of the 261 fallback requests generated (seed 1) and validated; **5 had hard-rule violations**, one took 164 s. See 12.3. |
| later | Report extended with equations (from the base paper) and 10 floor-plan figures (1, 2 and 3 floors); still 29 pages, max 35% blank. |
| later | User rule recorded: commit only after every test or run is perfect. Logs updated (this section, `HANDOFF.md`, `CODE_CHANGE_LOG.md`, `CHANGE_OVERVIEW.md`). |

### 12.2 Status changes

* Grid cache: complete for all 936 supported requests (was 73% in section 11). Estimate for "Shared-grid search
  and cache" is about 85%, but see 12.3: quality of the fallback grids is not yet established.
* Fast tests: 224 passed, 2 skipped, 0 failed (was 223/2/1). Slow tests (33) not run this session.
* Deliverables for the college now exist: report (LaTeX, 29 pages, preview PDF) and project diary (PDF).
* Estimated completion: unchanged at about 75–80% overall (section 11.4); the cache work is done, the open items
  in 12.3 and 12.4 remain.

### 12.3 Open problem (decision needed from the user)

261 of 936 prebuilt requests ended on a fallback grid (248 "no grid met the corridor target", 13 "no grid gave
clean plans"). In the 14-request sample, 9 passed every hard rule and 5 failed:
2 floors 1 bed/1 bath/2 kitchens (1 violation); 3 floors 2 bed/1 bath/2 kitchens (1); 3 floors 2 bed/3 bath/2
kitchens (2); 3 floors 2 bed/4 bath/2 kitchens/3 balconies (4 violations, 164 s); 3 floors 7 bed/2 bath/2
kitchens/3 balconies (1). Options: restrict the supported range, improve the planner for these mixes, or accept
and document. Whether to revert `876845c` (committed before this check) is also undecided.

### 12.4 Pending work

1. Decision on 12.3, then a wider check (all 261 fallback requests, several seeds) with
   `experiments/check_fallback_grids.py`.
2. Grid-search speed-ups (plan memo keyed by counts/stair/seed, per-candidate submission, worker cap above 8),
   bounding building attempts to the 45 s budget, then the unbuilt rules (one door per room, thin corridor
   network, "schematic only" notice), E1–E5 re-run and learned-scorer ablation.
3. Commit the uncommitted files (logs, `report/`, helper scripts, result logs) only when every test and run is
   clean and the user agrees (standing rule).
4. If the supported range changes, update the report's Chapter 4 timing section, conclusion and abstract, and
   re-measure page blank space (`report/tools/measure_blank_space.py`).

### 12.5 Standing user rules

Commit only after every test and run comes out perfect. Never add Co-Authored-By or any AI attribution anywhere,
including the report and diary; all work is credited to the user. Follow the supplied format files; do not add
citations that are not in the project files; ask when a detail is unknown.

---

## 13. Session update — 23–24 Oct 2026 (IST)

This section supersedes section 12 where they differ (the open problem of 12.3 is resolved; 12.4 items 1–2 are partly done). Instructions for a new session: `docs/HANDOFF.md`. Times are approximate unless a commit hash is given (commit times come from git).

### 13.1 Events

| Time (IST) | Event |
|---|---|
| 23 Oct, afternoon | Started the check of all 261 fallback-grid requests (`experiments/check_fallback_grids.py`, seed 1, one request each). Finished in roughly 40 minutes (later requests were fast). |
| 23 Oct, evening | **Result: 50 of 261 (19%) broke a hard rule**; 49 had 2 kitchens; 30 had 1–2 bedrooms; slowest 141 s; 0 errors. Single-kitchen requests failed 1 of 67; two-kitchen about 25% of 194. |
| 23 Oct | **Decision (user: "do what you think is best"):** refuse those 50 exact mixes (option a, narrow form). Wrote `data/unsupported_requests.json` and `multi_floor.unsupported_reason`, enforced in the generator, API (422) and app. Tests: fast 224 passed, 2 skipped; slow 34 passed (first run of the slow suite). Commit `7ce1ff9` (22:13). Commit `876845c` was not reverted: its cache is still valid. |
| 23 Oct | Report updated: Chapter 4 now says 886 supported requests (936 − 50, counted exactly); first wording pushed the report to 31 pages with two near-empty pages, so it was shortened; back to 29 pages, maximum 35% blank. |
| 23 Oct | **Building time budget (item 1 of the pending list).** Retries now get a deadline (`MIN_FLOOR_BUDGET` 5 s). Profiling a 150 s request showed the time is in the macro planner's re-plan loop on the strict path (about 5.8 s per plan, up to 24 re-plans), not in the budget logic. A time check in that loop cut the request from 152 s to 77 s **but made a supported request break 2 hard rules**; this and a hard cap on the first attempt were **reverted**. Kept: the deadline for retries only. Slowest supported requests still take about 40–57 s on a first attempt. |
| 23 Oct | **"Schematic concept only" notice built:** drawn on every rendered plan (PDF and API PNG), banner in the app, `notice` field in the API. New test. Full suite 258 passed, 2 skipped. Commit `d304b66` (22:41). |
| 23 Oct | Report: removed the "add a notice" item from Future Work. |
| 23 Oct, night | **E1–E5 re-run** on the current pipeline (scripts changed nothing; outputs overwrite those of 25 Aug in `data/generated/`): N-WFC slower than WFC at every size (5×5 to 46×46: ratio 2.5 to 1.5, e.g. 46×46: 4.07 s vs 6.29 s); 0 exterior backtracks in all 75 N-WFC runs; E3: 16-tile non-subcomplete set gave 65% success and 4.85 exterior backtracks per run, the full set 100% and 0; E5 2×2 ablation: WFC/16 tiles 100% success 0% reachable, WFC/full 100% and 60%, N-WFC/16 tiles 75% and 0%, N-WFC/full 100% and 65%. The old "crossover near 19×19–25×25, N-WFC faster at large sizes" result (25 Aug, older code) no longer holds. The E-scripts' docstrings still say "90 tiles"; the tile set is 1,968. |
| 23 Oct, night | **Learned-scorer on/off test** (`experiments/scorer_ablation.py`, 4 requests × 20 seeds × on/off, validated by the independent checker): layouts **identical in all 80 pairs**, identical pass rate (100%) and quality, scorer only adds 1.5–2.3× time. Reason: the macro plan already fixes every subgrid's room type, so the scorer, which only rescales weights of allowed tiles, has nothing to decide. Results in `results/exp_scorer_ablation.csv`. |
| 23 Oct, night | **Research paper drafted** (`paper/paper.tex`, IEEEtran two-column, authors Baju, Mathew, John, Amal Jyothi College of Engineering). First 5 pages, then extended to 10 pages at the user's request: formal problem statement and equations, four condensed algorithm excerpts, 12 tables, 6 figures, appendix; acknowledgement "None". References only from the project files (the base paper's own list, Gumin, ResPlan). Items still marked [TO CONFIRM]: submission details, designations and e-mails, base-paper page range (written 892–904), ResPlan authors and venue. |
| 23 Oct | Room-share statistics measured for the paper (20 seeds, large 2-floor request): corridor 20.1–23.8% (floor 1) and 15.9–23.7% (floor 2); kitchen 11.2–14.6%; bedrooms 38.9% / 33.2%; all under the corridor cap. |
| 24 Oct | User asked for the four log files to be updated for the day's work and to be updated per change, as it happens. Saved as a standing rule (HANDOFF rule 5; memory `update-logs-as-you-go`). This section, `CODE_CHANGE_LOG.md` (re-generated, two new custom entries and a new Part C), `CHANGE_OVERVIEW.md` and `HANDOFF.md` were updated. |

### 13.2 Status changes

* **Open problem 12.3 resolved** by restricting the supported range: 886 of 936 requests supported. Caveat: one seed per request, so some refused mixes may work with other seeds, and a request that shares a grid with a refused one but has other counts is still allowed.
* **Tests:** full suite 258 passed, 2 skipped, 0 failed (run before the notice test was added; that test passed on its own). The slow suite had not been run before 23 Oct.
* **Done from the pending list:** slow tests; "schematic only" notice; learned-scorer ablation; E1–E5 re-run; retry deadline (the hard cap on the first attempt was rejected, see 13.1).
* **Still not done:** speed-up of the first-time grid search; one door per room; one thin corridor network across floors; commit of `report/`, `paper/`, `docs/tools/`, scorer script, E1–E5 re-run outputs and logs (waiting for the user's agreement).
* **Deliverables:** report (29 pages, due 26 Oct, final review 27–28 Oct), project diary, research paper draft (10 pages).

### 13.3 Updated completion estimate (judgement, not measurement)

| Measure | Estimate |
|---|---|
| Working software | about 90% |
| Performance work | about 80% (cache complete; search speed-up not started; first-attempt time bound not achievable without lowering quality) |
| Research evaluation | about 85% (E1–E5 and scorer test re-run on the current system; seeds and trial counts still small) |
| Written report and documentation | about 85% (report, diary, paper draft exist; paper has open placeholders) |
| **Whole project** | **about 85–90%** |

### 13.4 Lessons and corrections

* A quick "time check" in the planner looked safe and passed the fast tests, but a wider check (re-running supported requests with a known good seed) showed it traded correctness for speed; it was reverted. Rule of thumb adopted: after any change that cuts search effort, re-run known supported requests with the validator before keeping it.
* The Python `-I` flag removes the script's own folder from the import path; the `experiments/e*.py` scripts need it present (run them without `-I`).
* Process-end notices for a command that launched a background job report the launching shell, not the job itself; check the job's own process before assuming it is finished.

### 13.5 Pending work in priority order (24 Oct 2026)

Priority is set by the deadlines in the diary (report due 26 Oct; final review 27–28 Oct), then by risk to the deliverables, then by value. Effort is in sessions of a few hours.

| # | Item | Why this priority | Effort | Needs the user? |
|---|---|---|---|---|
| 1 | **Bring the report in line with the 23 Oct work.** Chapter 4 and the Future Work list still say the time/solvability experiments and the scorer test are future work; both were done on 23 Oct (E1–E5 re-run: N-WFC slower at every size, 0 exterior backtracks; scorer: identical layouts in 80 of 80 pairs). Re-measure blank space (limit 40%, last 35%) and refresh `Main_preview.pdf`. | Report is due 26 Oct; an out-of-date claim in a submitted document is the highest-cost error. | under 1 | No |
| 2 | **Smoke-test the app and the API against the latest commits** (`streamlit run app.py`, `uvicorn api:app --app-dir src`): generate a 1-, 2- and 3-floor building, check a refused mix shows the error, check the notice, check the PDF download. Only the test suite has covered the last commits. | Final review (27–28 Oct) is a live demonstration. | under 1 | No |
| 3 | **Close the paper's placeholders:** affiliations, e-mails and designations of the three authors, author order and corresponding author, the base paper's page range (written 892–904), ResPlan authors and venue, target venue and page limit, code-availability line. Then re-compile and re-check length (10 pages now). | Paper cannot be finalised without them; independent of the 26 Oct deadline. | under 1 after answers | **Yes** |
| 4 | **Final consistency pass over the diary** (weeks 16–17 are written as planned; update to what happened) and over the four log files after items 1–3. | Diary and logs must match what was actually done. | under 1 | Dates for weeks 16–17 |
| 5 | **Commit the uncommitted deliverables** (`report/`, `paper/`, `docs/tools/`, scorer script, E1–E5 outputs, log files) when the user decides (see HANDOFF; do not ask again). Code is committed only when every test and run is clean. | Work was lost in earlier sandbox resets, but the timing is the user's call. | trivial | **Yes (timing)** |
| 6 | **Quick clean-ups:** fix the "90 tiles" wording in the E1–E5 script docstrings (tile set is 1,968); drop `__pycache__` from any listing; keep README test counts current (258). | Small, avoids confusing a reader. | under 1 | No |
| 7 | **Speed up the first-time grid search** (plan memo keyed by counts/stair/seed; per-candidate submission; worker cap above 8; share ground-floor plans between prebuild requests). Keep chosen grids identical. | Not needed for the supported range (all cached); matters only for unseen requests. | 1–2 | No |
| 8 | **Re-test the 50 refused mixes with more seeds** (`experiments/check_fallback_grids.py`) to see whether some can be re-allowed, and fix the list if so. | Refusal list is based on one seed; improves coverage but changes nothing already claimed. | 1 plus compute | No |
| 9 | **One door per room** (soft rule; about half the rooms currently report not exactly one). | Real requirement, but may reduce generation reliability; risky this close to the deadline. | 1–2 | Whether to keep in scope |
| 10 | **One thin corridor network across all floors.** | Highest risk (touches planner and solver); likely to be left as future work. | 2–3 | Whether to keep in scope |
| 11 | **Optional research:** rank macro plans with ResPlan statistics instead of rescaling tile weights (untested idea); more seeds and trials for E1–E5 and the benchmarks; record the origin of the door look-ahead (unknown). | Strengthens the paper; not needed for the deadlines. | 2+ | No |

If time runs short, items 1–4 protect the deadlines; items 7–11 can be reported as future work, which the report and paper already do. Whenever an item is started or finished, record it in this logbook, in `HANDOFF.md`, in `CODE_CHANGE_LOG.md` (re-run the generator) and in `CHANGE_OVERVIEW.md` (standing rule 5 in `HANDOFF.md`).

### 13.6 24 Oct 2026 (IST): literature survey paper in the IJERA format

At the user's request a literature survey paper was written in the layout of the supplied IJERA survey (`survey/survey.tex`, `survey/survey.pdf`, 6 pages; figures drawn by `survey/make_figs.py`, vector PDF and EPS). Author Alfred Joseph Baju; guide Ms. Linsa Mathew (details copied from the sample). Eight sources: Gumin, Karth and Smith, Merrell, Bailly and Levieux, Kim et al., Babin and Katchabaw, Nie et al., ResPlan. Only the base paper (full text) and the ResPlan README were read in full; the others rest on published abstracts or the base paper's account, and the paper says so. Corrections found while writing: the base paper's page range is 892-902 (the earlier 892-904 in `paper/paper.tex` was wrong); ResPlan authors are Abouagour and Garyfallidis (arXiv:2508.14006). `paper/paper.tex` was not changed. Not committed.

### 13.7 24 Oct 2026 (IST): survey rewritten from project material only

The survey (`survey/survey.tex`, 10 pages, IJERA template with two author blocks) was rewritten at the user's request to use only information in the project: the base paper (full text), the ResPlan README, the code, the docs and the saved results. Everything taken from the web in 13.6 (abstracts of the five works the base paper cites, the ResPlan author names) was removed; those works are now described only as the base paper describes them, and ResPlan is cited as "Anonymous" as in its own README. Title now names Nested Wave Function Collapse. Base paper pages (892-902) confirmed from the PDF page headers. References are numbered in order of first citation. Not committed.

### 13.8 24 Oct 2026 (IST): survey recast as a pure literature review

At the user's request the survey (`survey/survey.tex`, 7 pages) no longer describes the project implementation. It reviews five sources read in full: Nie et al. (base paper), Zzyzek (Punch Out Model Synthesis), Babin and Katchabaw, Alaka and Bidarra, and Liu et al. (building layout review), with Gumin, Karth and Smith and Merrell cited only as these sources describe them. Only four of the five attached papers arrived besides the base paper; the user's fifth was not received. Not committed.

### 13.9 24 Oct 2026 (IST): review re-centred on the project topic

The survey was reworked so that the five sources (Nie, Zzyzek, Babin and Katchabaw, Alaka and Bidarra, Liu et al.) are read for the project topic: each section gives what the source offers, the influence or parallel for the project, and the contrast and contribution. Project facts used come from the logbook, results and benchmarks only. Honest caveat recorded in the text: the macro-planner idea came from the 14 Aug diagnosis, and the parallel with Alaka and Bidarra is noted in hindsight. New subtitle: "From Game Tiles to Floor Plans: How Constraint-Based Generation Learns to Build Homes". Not committed.

### 13.10 24 Oct 2026 (IJERA LaTeX template applied)

The user supplied the real IJERA LaTeX template (`conference_101719.tex`). A new file, `survey/survey_ijera.tex` (PDF `survey/survey_ijera.pdf`, 6 letter-size pages), follows it exactly: IEEEtran conference class, fancyhdr header and footer (IJERA Volume 07, Issue 01), ordinal author blocks, `\section*` Acknowledgment and References. The template states subtitles are not captured and must not be used, so the subtitle was merged into the title. `survey/survey.pdf` (earlier version) was left unchanged. Not committed.

### 13.11 24 Oct 2026 (IST): IJERA review copy

Journal rule found on its site: manuscripts must be a single PDF in the IJERA review template, and the review copy must carry no author names or affiliations. New files `survey/survey_ijera_review.tex` and `.pdf` (6 pages) copy the content of `survey_ijera.tex` unchanged, drop the author block, and use the header and footer of the supplied template PDF (ISSN:2230-9993, IJERA Volume 07, Issue 01). Earlier files untouched. The named-author version is for the camera-ready stage. Not committed.

### 13.12 24 Oct 2026 (IST): survey (not review) for IJERA

At the user's request the earlier "review" was replaced by a true survey: `survey/ijera_survey_review.tex/.pdf` (anonymous, for submission) and `survey/ijera_survey.tex/.pdf` (with author names for camera-ready), 11 pages, IJERA template. Organised by taxonomy (PCG background, constraint-based tiling, scaling, guidance and control, building layout generation, comparison, gaps, directions) instead of by paper; no project results are reported. Sources: only the five provided documents; works they describe are cited as reported there. Built by `survey/build_survey.py` from `body_survey.tex`. Earlier files untouched. Not committed.

### 13.13 24 Oct 2026 (IST): survey extended with two full papers

The user supplied Genetic-WFC (Bailly and Levieux) and HouseDiffusion (Shabani et al.) in full. `survey/body_survey.tex` now has a detailed Genetic-WFC subsection (method, parameters, Table of fitness, timing) and a HouseDiffusion paragraph (representation, attention, denoising, RPLAN results, ablation) with tables; the guidance table now shows real evidence for genetic search. Both ijera_survey files rebuilt (12 pages); previous body kept as `body_survey_v1.tex`. Not committed.

### 13.14 25 Oct 2026 (IST): report updated and appendix added

At the user's request the project report was updated to the latest state, using a classmate's Phase I report only as an example of layout (no content copied). Chapter 1 (objective and organization), Chapter 3 (supported range of 886 requests and 50 refused mixes, retry budget, scorer note, new section on the Streamlit application and REST service with the schematic notice), Chapter 4 (E1-E5 re-run table, scorer on/off result, room shares, first-attempt time of 40-57 s) and Chapter 5 (conclusion, limitations, future work) and the abstract were revised. An appendix was added: A project timeline (from this logbook), B three application screenshots supplied by the user (home page, control panel, recent generations), C publication details from the submission e-mail (IJERA, submission 523, 25 Oct 13:47) and the department vision/outcomes page as the last page. Build: tectonic, 37 pages, maximum blank 35%. Not committed.

### 13.15 25 Oct 2026 (IST): report literature survey rewritten, front matter pages

At the user's request Chapter 2 of the report was rewritten from the seven papers used for the survey paper (Nie et al.; Zzyzek; Bailly and Levieux; Babin and Katchabaw; Alaka and Bidarra; Liu et al.; Shabani et al.), one section per paper in the format of the example report (authors, introduction, proposed system, dataset, results, conclusion, advantages, disadvantages), plus a background section and a summary table and research gap. References 9-12 were added to the report's list from the survey's bibliography. A 'Scope of the Report' section was added to Chapter 1. The list of tables, list of figures and abbreviations now each start on a new page even with white space (the 40% blank rule is waived for those pages and, because the contents list runs to two pages, for its second page). Report is now 52 pages. Not committed.

### 13.16 25 Oct 2026 (IST): floor plans moved to the appendix

At the user's request the ten generated floor-plan figures were moved from Chapter 4 (section 'Generated Floor Plans') to Appendix B, which is now 'Screenshots of the Prototype and Generated Floor Plans'. Chapter 4 now points to Appendix B. Report is 53 pages. Not committed.

### 13.17 25 Oct 2026 (IST): publication on its own page

Appendix C (publication) now starts on a new page and its table and e-mail figure stay on that page (float package, [H]). Report is 53 pages. Not committed.

### 13.18 25 Oct 2026 (IST): scorer and room-share sections restored to Chapter 4

When the floor-plan figures were moved to Appendix B (13.16), the sections 'Learned Scorer On and Off' and 'Room Shares' were moved with them by mistake (they showed as 5.1 and 5.2 in the appendix). They are back in Chapter 4 as 4.5 and 4.6, and Appendix B holds only the app screenshots and floor plans. Report is 54 pages. Not committed.

### 13.19 25 Oct 2026 (IST): Appendix B screenshot layout

Figures B.1 and B.2 now share one page and the control panel (B.3) is enlarged on its own page. Report is 54 pages. Not committed.

### 13.20 25 Oct 2026 (IST): Figures B.12 and B.13

The two three-floor plans (B.12, B.13) now share one page, each laid out as two floors above and one below, enlarged from 0.32 to 0.36 of the text width per floor image. Report is 54 pages. Not committed.

### 13.21 25 Oct 2026 (IST): PRIORITY CONCERN - random generation has no macro-zoning

**Observed (user, 25 Oct):** when the application is used without 'Control exact room counts' (the 'Random' mode shown on the home page), the plan has no macro-zoning. Room types are scattered: living, balcony, kitchen, bedroom, bathroom, corridor and staircase cells are mixed across the grid, there are several staircases and several kitchens, living areas are split into pieces, and corridors are fragments. The screenshot is saved as `docs/media/random_generation_no_macrozoning_2026-10-25.png` (a Random-mode plan on a large grid, 'Schematic concept only' notice at the bottom). It is evidence of the problem, not a passing result.

**Requirement (user):** macro-zoning must also exist for randomly generated plans, not only when exact room counts are requested.

**Likely cause (from reading `app.py`, not yet tested):** the macro planner (`solve_zoned_with_exact_counts`, shared grid, validator-checked rules) is used only when `zoning_enabled` is true, which is the exact-counts mode; the random path calls `solve_nwfc` directly (`_generate_single_floor`, around lines 198-225), so no macro plan restricts the room types of the subgrids. This is the same weakness that the benchmarks show for raw N-WFC output: reachability of every room from an entrance was 0-65% (E5) and 0-5% on grids from 31x31 upward (benchmark A).

**Impact:** the first screen a reviewer sees in the live demonstration (27-28 Oct) is Random mode, and its output contradicts the report, which says plans have exact counts, one living room, a connected corridor and one staircase per floor. The report's claims hold for exact-count mode only.

**Not done yet:** no code was changed. Next step is to decide how random mode should work (see HANDOFF section 5, item 0): the simplest consistent option is to draw random room counts within the supported range and send them through the existing macro-planner path, so every rule and the validator apply; the alternative of making the checkbox default to on hides the problem but does not fix it. Any change must be re-checked with the validator on known supported requests, and the report (Chapter 3 app section, Appendix B figures) must be updated to match.

### 13.22 25 Oct 2026 (IST): summary of the report work done this session (all uncommitted)

* 13.14 report updated to the latest state, appendix (timeline, screenshots, publication proof, department page).
* 13.15 Chapter 2 rewritten from the seven survey papers, Scope section, references 9-12, lists and abbreviations on new pages.
* 13.16-13.20 layout changes: floor plans moved to Appendix B; scorer and room-share sections restored to Chapter 4 (4.5, 4.6); publication on its own page; B.1 and B.2 on one page with B.3 enlarged; B.12 and B.13 on one page.
* Current report: 54 pages, `report/Main_preview.pdf`. Open items for the report: confirm the author list in Appendix C; the concern in 13.21 may require changes to Chapter 3 (application section) and Appendix B.

### 13.23 25 Oct 2026 (IST): random generation now uses macro-zoning (13.21 fixed, uncommitted)

Cause confirmed in `app.py`: with 'Control exact room counts' off, the plain `solve_nwfc` path ran. Fix: Random mode draws a supported request from the seed (`draw_random_request`: 1-3 floors; bedrooms from `2*floors-1` to 6; bathrooms 1 to min(2*bedrooms, 5); one kitchen; 0-2 balconies on upper floors; refused mixes skipped) and sends it through the existing macro-planner paths (single-floor and multi-floor), so every rule and the validator apply. The drawn request is displayed. The 'Plan size' slider is gone. Verification: 8 seeds through the real app (Streamlit AppTest) with no exceptions, all floors structurally valid and reachable; independent validator on drawn requests via `generate_multi_floor_building`: seeds 100-119 gave 3 of 20 with hard violations (corridor share, bathrooms flush), all with 1-2 bedrooms on 2-3 floors, so the bedroom minimum `2*floors-1` was added; seeds 200-249 then gave 50 of 50 clean. Fast suite 224 passed, 2 skipped. Caveat: the validator runs used the multi-floor builder for 1-floor requests, while the app's single-floor path is `_generate_single_floor` (only the 8 app runs covered it). The report (Chapter 3 app section, Appendix B screenshot of Random mode) still needs updating. Not committed.

Report follow-up (25 Oct): Chapter 3 section 3.11 (control panel) now describes random mode as drawing floors and room counts from the seed and planning them with the macro planner; still 54 pages, only list pages and appendix figure pages above 40% blank (as before). Appendix B screenshots of the old control panel/Random mode were not replaced: new screenshots from the user are needed.

### 13.24 25 Oct 2026 (IST): diary, report-format check, presentation

Project diary updated (`report/Project_Diary.tex/.pdf`, 3 pages): week 15 now covers 19-25 Oct (fallback check and 50 refused mixes, notice, E1-E5 re-run, scorer test, paper, survey submission, random mode); week 17 list of Phase II work corrected. Report checked against the prescribed template in `~/Downloads/Report Format Project`; differences listed to the user, none applied yet (top margin 2.5 cm vs 3 cm, footer text, title line 'A PROJECT REPORT' vs 'A PROJECT PHASE I REPORT', logo scale, title spacing). 20-slide presentation written to `docs/NWFC_Project_Presentation.pptx` (python-pptx; rendered and checked in LibreOffice). Not committed.

Template alignment (25 Oct): report footer now 'Department of Computer Science and Engineering,AJCE' and title line 'A PROJECT PHASE I REPORT' as in the prescribed project template; still 54 pages, same pages over 40% blank as before (lists and appendix figures). Margins, logo scale and title spacing not changed. Not committed.

### 13.25 26 Oct 2026 (IST): presentation guide

`docs/PRESENTATION_GUIDE.md` written: per-slide explanation of `docs/NWFC_Project_Presentation.pptx` (what to say, numbers with sources, caveats), a 10-minute cut plan, demo plan, Q&A bank, timeline and a list of corrections not to repeat on stage. Slide 3 now carries a caption saying its chart is the project's own measurement, not the base paper's (the deck was rebuilt). Not committed.

### 13.26 26 Oct 2026 (IST): project title changed

Project title changed at the user's request to "Generalizing Nested Wave Function Collapse to Structurally-Constrained Architectural Floor-Plan Generation" (was "Generation of Multi-Floor Architectural Floor Plans using Nested Wave Function Collapse"). Updated in `report/title.tex`, `report/certf.tex`, `report/declaration.tex` and `report/Project_Diary.tex`; the report (`report/Main_preview.pdf`, now 55 pages because the longer title wraps over five lines) and `report/Project_Diary.pdf` were rebuilt with tectonic. Not changed: the paper, survey, presentation, app and the older logbook entries, which still use the earlier title. Not committed.

Certificate page fixed (26 Oct): the longer title pushed "Head of Department, CSE" onto a second page; `report/certf.tex` spacing tightened (smaller logo, smaller gaps) so the certificate is one page again. Two results tables in `report/intro.tex` made `\small` (one with tighter column padding) to remove overfull-box warnings. Report back to 54 pages; no errors, one 1.5 pt overfull in an Appendix B heading left as is. Not committed.

Certificate signing space restored (26 Oct): 2 cm gap above the supervisor/coordinator names and above the HoD name in `report/certf.tex`; still one page, report 54 pages. Not committed.

### 13.27 26 Oct 2026 (IST): TODO, N-WFC slowdown fix (not implemented)

Investigation (26 Oct, nothing changed): N-WFC measured about 2.0x slower than WFC because `_weighted_shuffle` (`src/nwfc.py`) orders every candidate tile up front, recomputing all weights after each pick (k-squared weight calls; 4.46 million `effective_weight` calls against 625 collapses at 25x25, 46% of profiled time). Plain WFC does one weighted pick per cell. Scratch test with a lazy generator (same weighted distribution, draws a tile only when the previous one fails): 25x25 WFC 0.93 s, N-WFC 1.50 s, lazy 0.86 s; 46x46 WFC 3.51 s, N-WFC 5.20 s, lazy 2.99 s. 30 seeds: all grids edge-consistent, room-type shares within about 0.5 points; same-seed grids differ from before (0 of 30 identical). The "N-WFC about 2x slower" result is therefore an implementation artifact.

**To do (waiting for the user's go-ahead):**
1. Replace `_weighted_shuffle` with a lazy generator in `src/nwfc.py` (consider `PENDING_CANDIDATE/nwfc.py`); add a test (every tile yielded once, heavier tiles favoured). Optionally cut per-subgrid reset/boundary setup.
2. Run the full test suite and `python experiments/prebuild_grids.py --check` (expect 0 requests to build).
3. Re-run E1-E5 and the benchmarks; refresh `data/generated/` and `docs/BENCHMARKS.md`.
4. Update every place that says N-WFC is about 2x slower (1.06x with Layer 2): `report/intro.tex` (about lines 438-460, conclusion, abstract, diary), `paper/paper.tex` (line 318 and discussion), `survey/survey_ijera.tex`, `README.md` (line 131), `docs/PRESENTATION_GUIDE.md`, `docs/NWFC_Project_Presentation.pptx` (slides 3 and 15), HANDOFF, change log and overview.
5. Decide whether to keep the old result as a short "before the fix" note, and whether saved figures (Appendix B plans, demo images) are kept from the current run.
Not started.

### 13.28 26 Oct 2026 (IST): presentation re-edited

`docs/NWFC_Project_Presentation.pptx` re-edited (still 20 slides): new project title on slide 1; slide 4 is now Methodology (Reproduce, Design, Diagnose, Control, Verify, Extend and deliver; replaces Objectives and absorbs old slide 7); new slide 5 System architecture (five layers with modules) and slide 6 Technology stack; slide 7 pipeline rebuilt as six rows naming each stage's modules; old slides 11 and 12 merged into slide 12 (Validator and learned scorer); footers renumbered. Results slides, charts and screenshots untouched (slide 15 still says N-WFC about 2x slower; see TODO 13.27). Rendered through LibreOffice (Flatpak) and checked slide by slide. `docs/PRESENTATION_GUIDE.md` renumbered and extended to match (new sections for slides 4 to 7 and 12, cut plan 1, 2, 7, 9, 10, 11, 15, 16, 19, 20). The build script is not in the project (it was written in the session scratchpad); python-pptx is not installed in `venv`. Not committed.

### 13.29 26 Oct 2026 (IST): app fixes (app.py)

Found by reading `app.py` and driving it with Streamlit's AppTest: heavy requests slow (random seed regenerates up to 5 times; 2 floors 8 bed/8 bath/2 balc: 12.8 s in the app against 7 s direct), multi-floor and Random runs never added to "Recent generations", download buttons caused a rerun that wiped the plans, no independent rule check shown, refused mixes only reported after clicking Generate. Changes in `app.py`: (1) download buttons use `on_click="ignore"` (`requirements.txt` streamlit>=1.43); (2) history recorded for multi-floor runs and shown before `st.stop()`; (3) an "Independent rule check" box (`constraints.validate_building` / `validate_floorplan`) after every exact-count or Random run, with the broken rules listed when the best plan found still breaks a hard rule; (4) sidebar shows refused mixes (unsupported list, more than 2 bathrooms per bedroom) as an error and disables Generate; (5) rough time estimate in the sidebar and spinner (`estimate_time_text`; measured: heavy mix 1 floor about 19 s, 2 floors about 7 s, 3 floors about 13 s with a fixed seed; Random seed up to 3x). Verified through AppTest: maximum supported requests all generate and pass every hard rule: 1 floor 8 bed/8 bath/2 kit (19 s), 2 floors 8/8/1 kit/3 balc (7.3 s generation), 3 floors 8/8/2 kit/3 balc (32.8 s, random seed). Refused mixes disable the button. 22 tests in test_new_features, test_service, test_api pass (slow tests not run). Not committed. Estimates for lighter mixes are scaled guesses.

### 13.30 26 Oct 2026 (IST): "Failed to generate floor 1" in the app, 3 floors 8 bed/8 bath/1 kit/2 balc

User screenshot: the app stopped with "Generation failed: Failed to generate floor 1 after 30 attempts." for that request. Could not reproduce: 6 + 40 + 160 direct runs of `generate_multi_floor_building` (random seeds, 8 in parallel), 72 runs with Layer 2 and/or the scorer switched off, and 6 runs through the app itself all succeeded (hard rules 0 violated in the checked ones). The error is raised when `solve_zoned_with_exact_counts` returns no grid within its attempt and wall-clock budget, so a rare seed or a busy machine are the likely causes (not shown). Changes: `app.py` now tries another seed (up to the 5 fresh tries) when a Random-seed run fails, in both the multi-floor and one-floor paths, and only reports the error when a Specific seed fails or every try fails (message now includes the seed, no doubled full stop); `src/multi_floor.py` error text now states the real attempt count and time budget (it printed the base attempt count, 30, while the floor had a limit of 60). Checked by forcing a first-call failure through AppTest (Random seed: retried and succeeded; Specific seed: error shown). 50 tests in new_features, service, api, suites pass. Not committed. If it recurs, note the seed shown in the error and send it so it can be reproduced.

### 13.31 26 Oct 2026 (IST): presentation explainer and video brief

New files: `docs/NWFC_Presentation_Explained.pdf` (22 pages: cover, one-page project summary with glossary, then one page per slide with the slide image and a plain-language explanation and numbers; LaTeX source and slide PNGs in `docs/explainer/`, built with tectonic), `docs/NWFC_Project_Presentation.pdf` (LibreOffice export of the 20-slide deck), and `docs/GEMINI_VIDEO_BRIEF.md` (instructions for Gemini to produce a 6-minute narrated video from the deck and the explainer PDF: attachments, accuracy rules, cheat sheet of figures, 12-scene plan with timings, style guide, prompt format, what to return). The explainer's slide 15 states the 2x slowdown and that it was traced to the tile-ordering step (TODO 13.27). Not committed.

Gemini brief rewritten (26 Oct) as a single ready-to-paste prompt (`docs/GEMINI_VIDEO_BRIEF.md`): role, deliverables in order, rules, fact list, 12-scene plan, style. Not committed.

### 13.32 26 Oct 2026 (IST): presentation restructured to the final-review outline

The user required the final-review deck to include Introduction, Problem definition, Literature Survey, Proposed System, Hardware/Software used, Applications, Advantages, Conclusion, References and Publication details. `docs/NWFC_Project_Presentation.pptx` (still 20 slides; rendered and checked through LibreOffice) is now: 1 Title; 2 Introduction (new); 3 Problem definition; 4 Literature survey (table of the seven reviewed works, and the research gap, from report Chapter 2); 5 to 12 Proposed system (methodology, architecture, pipeline, tile set and constraints, macro planner and layout rules merged, shared grid, validator and scorer, prototype with app screenshot and two generated plans merged); 13 and 14 Results (charts untouched); 15 Hardware and software used (AMD Ryzen 7 7435HS, 16 threads, about 15 GB, no GPU, from `lscpu` and `free` on this machine; the report only says "Linux workstation with 16 processor cores"); 16 Applications (new; intended uses, not validated); 17 Advantages (new); 18 Conclusion (with limits and Phase II); 19 References (the 12 report references); 20 Publication details (IJERA survey submission 523, 25 Oct 2026, from Appendix C). Removed from the deck: Other findings, Challenges and lessons, Status and limits (content kept in the guide). Section labels added above titles of slides 5 to 14. Rebuilt `docs/NWFC_Project_Presentation.pdf`, `docs/NWFC_Presentation_Explained.pdf` (22 pages, source in `docs/explainer/`) and the scene plan in `docs/GEMINI_VIDEO_BRIEF.md` (14 scenes). `docs/PRESENTATION_GUIDE.md` has a note with the new order and a mapping; its sections are not rewritten. Backup of the previous deck was kept only in the session scratchpad. Not committed. To confirm with the user: the authors listed on slide 20 (from the survey file), the statement that a full IEEE paper is drafted for later submission, and the applications wording.

### 13.33 26 Oct 2026 (IST): explainer PDF rewritten in detail

At the user's request ("explain in detail, do not skim") `docs/NWFC_Presentation_Explained.pdf` was rewritten: 43 pages, about 13,000 words (was 22 pages of short paragraphs). It has a contents list, a one-page summary with glossary, then a section for every one of the 20 slides (image, what is on the slide, how the mechanism works, numbers with sources, caveats), Appendix A (examiner questions and answers, updated for the N-WFC slowdown finding) and Appendix B (timeline). Sources: report Chapters 2 to 4, `docs/BENCHMARKS.md`, `docs/ARCHITECTURE.md`, the guide, logbook and the 26 Oct measurements. The LaTeX source is split into `docs/explainer/part1.tex` to `part4.tex` (the combined `NWFC_Presentation_Explained.tex` is what tectonic compiles; slide images in `docs/explainer/slides/`). Not committed.

### 13.34 27 Oct 2026 (IST): log files brought up to date (summary of 25-26 Oct)

All four log files were reviewed and refreshed at the user's request. `HANDOFF.md`: current-state heading dated 27 Oct; new section 3b collects the 25-26 Oct changes (the stray bullets that had been appended after the document map were moved into it); pending item 1b added for the N-WFC tile-ordering fix; item 2 (smoke test) marked partly done; document map lists the deck, explainer, Gemini brief, guide and `docs/explainer/`. `CHANGE_OVERVIEW.md`: start-here items updated; new theme 2.10; two known-gap entries added. `CODE_CHANGE_LOG.md` regenerated from `docs/tools/make_code_change_log.py` (custom lines for 26 Oct). Logbook: entries 13.26 to 13.33 plus this one.

Files created or changed on 25-26 Oct (all uncommitted): `app.py`, `src/multi_floor.py` (message only), `requirements.txt` (streamlit>=1.43), `report/title.tex`, `certf.tex`, `declaration.tex`, `Project_Diary.tex` and `.pdf`, `report/intro.tex` (two tables made `\small`), `report/Main_preview.pdf`, `docs/NWFC_Project_Presentation.pptx` and `.pdf`, `docs/NWFC_Presentation_Explained.pdf`, `docs/explainer/`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/PRESENTATION_GUIDE.md`, `docs/PROJECT_LOGBOOK.md`, `docs/HANDOFF.md`, `docs/CHANGE_OVERVIEW.md`, `docs/CODE_CHANGE_LOG.md`, `docs/tools/make_code_change_log.py`. Tests: 50 passed in test_new_features, test_service, test_api and test_suites after the app changes; the full suite (258 passed on 23 Oct) was not re-run. Final review is 27-28 Oct. Open items for the user: go-ahead for the N-WFC fix (13.27); confirm authors and paper-draft line on deck slide 20, the applications wording and the hardware line; whether to change the title in the paper, survey and deck footers; when to commit.


### 13.35 7-8 Dec 2026 (IST): N-WFC tile-ordering fix applied; survey reworded; checks re-run (all uncommitted)

Done on the go-ahead for the plan in 13.27 (order: anything that can change a number first, documents last).

**Environment.** The system Python moved from 3.14 to 3.15.2 and the old `venv` stopped working (its `lib/python3.14` was orphaned; an earlier "pass" was a masked pytest exit status). A new environment `../venv315` (project root's parent folder) was built from `requirements-dev.txt` and `requirements-api.txt`; use `../venv315/bin/python` from now on. `results/environment.json` now reads Python 3.15.2. The paper's older benchmark tables were measured on Python 3.14.7, so times differ for that reason too. Baseline before the fix: 259 passed, 2 skipped.

**Fix.** `_weighted_shuffle` in `src/nwfc.py` is now a lazy generator: weights are computed once per candidate and the next tile is drawn only when the backtracking search asks for it (before, every weight was recomputed after each pick, a quadratic cost). Same distribution of draws, different random stream, so same-seed layouts differ from before. Tests added in `tests/test_nwfc.py`: every candidate yielded exactly once; heavier tiles come first about 90% of the time (2000 draws, 0.86-0.94); each weight computed once (50 calls). `tests/test_contradictions.py::test_nwfc_recovers_and_reports_where_it_struggled` was re-pinned from seed 28 to seed 61 (seed 28 no longer backtracks under the new stream; the contradiction-recording code is unchanged; result checked deterministic over two runs). "90 tiles" corrected to "1,968 tiles" in `experiments/e3_solvability.py` and `e5_ablation.py`.

**Result (E1-E5 and benchmarks re-run; `results/TABLES.md` regenerated, old tables kept only in the session scratchpad).**
* Layer 2 off (edge matching only): N-WFC is slower than WFC by 1.40x at 7x7 (0.059 s against 0.042 s), 1.28x at 10x10, 1.12x at 25x25, and at parity at 46x46 (3.19 s against 3.18 s). Before: about 2x.
* Layer 2 on (the real pipeline): N-WFC is 1.03x slower at 7x7, then faster from 10x10 upward, by 5% at 10x10 and about 14% at 46x46 (9.1 s against 10.6 s). Peak memory about 5.2-5.6 MiB, constant.
* The 26 Oct scratch test (N-WFC 8-15% faster than WFC) holds only with Layer 2 on. Documents must quote the measured table, not the scratch figures.
* Structural guarantee: 0 exterior backtracks in all runs. Curated 16-tile set (not subcomplete) fails in the expected way (0% in E-D table). Core 5% subset: N-WFC 83% success.
* Pipeline (B): every request type passes every hard rule in 100% of builds (20 each; large 2f was 80% before). Times: small 1f 0.9 s, medium 1f 1.4 s, large 1f 1.8 s, medium 2f 5.9 s, large 2f 9.4 s, dense 2f 3.6 s, large 3f 8.2 s. B's times are above the old table because the old table was measured before the grid cache was prebuilt; this is not a solver regression.
* Seeds (E): same seed gives the same layout in 100%; distinct layouts small 1f 85%, medium 1f 90%, large 1f 45% (was 60%), medium 2f 95%, raw N-WFC 25x25 100%. The large 1f drop is within what 20 seeds can produce; reported as measured.
* Scorer on/off re-run (4 requests x 20 seeds, `results/exp_scorer_ablation.csv`): identical layouts in all 80 pairs, all 80 pass every hard rule; the scorer now adds about 5-15% time (was 1.5-2.3x on 23 Oct, which the documents still say).

**Re-checks.** Full suite: 262 passed, 2 skipped (7 min 13 s). `prebuild_grids.py --check`: 0 requests to build, so `GRID_CACHE_VERSION` was not bumped and the 886 supported / 50 refused split stands. Re-check of all 261 fallback requests with the refusal list lifted in memory, seed 1: all 211 supported mixes pass; 49 of the 50 refused mixes still fail; one now passes (2 floors, 1 living, 3 bed, 3 bath, 2 kitchen, 3 balcony, grid 9x11, 43.5 s). One seed is not enough to re-allow it, so `data/unsupported_requests.json` was not changed (that is item 8 in HANDOFF section 5).

**Smoke test of the app and API (8 Dec).** API: `/health` ok; 3 bed/2 bath, 1 floor, 4 candidates returned 200 in 2.7 s (valid, quality 80.3, no hard violations, PNG included); a refused mix returned 422 with the "try one kitchen" message; a repeat request returned a new layout (seed changed, "layouts already returned" 1). Streamlit: starts cleanly, health ok, and a Generate click through AppTest gave no exceptions, "every hard layout rule passes (quality 85/100)" and "Exact room counts achieved". Not checked: a real browser, the PDF export's content.

**Literature survey.** `survey/survey_ijera_reworded.tex` and `.pdf` (6 pages) were made from `survey_ijera.tex`: only the highlighted passages were reworded (plain formal wording, content unchanged) and the highlighting removed; the original files are untouched.

**Left to do (waiting for the user where marked).**
1. Documents still quoting the old results: `report/intro.tex` (about lines 438-460, conclusion, abstract, diary weeks), `paper/paper.tex` (line 318 and discussion), `survey/survey_ijera.tex` and the reworded copy, `README.md` (line 131 "2x slower"; line 159 stale-test note; lines 26-27 test-time estimates), `docs/PRESENTATION_GUIDE.md`, `docs/NWFC_Project_Presentation.pptx` (slides 3 and 15), the explainer, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/BENCHMARKS.md` (old tables), plus the scorer figure (1.5-2.3x) everywhere it appears. Then re-measure the report's blank space.
2. Needs the user: affiliations, e-mails, designations, author order, venue and page limit; ResPlan authors (arXiv 2508.14006); base-paper pages (892-902; paper says 892-904); Appendix B screenshots (the old ones may show the removed Plan size slider); which documents take the new title; whether one door per room and the single thin corridor network stay in scope; whether to spend a session re-testing the refused mix above with more seeds (if it passes reliably: 887 supported / 49 refused, cache rebuild, counts changed in the documents).
3. Diary weeks 16-17 are still written as planned.
4. Commit nothing until the user says so and everything is clean.


### 13.36 8 Dec 2026 (IST): inputs and decisions needed from the user (for the next session)

Nothing below can be settled from the code or the documents; each blocks the item named. "Default" is what will be done if the user says "use your judgement".

**A. Details for the paper and survey (block "close the paper's placeholders")**
1. Affiliations, e-mail addresses and designations of each author. No default (not invented).
2. Author order and which author is the corresponding author. Default: Alfred Joseph Baju first and corresponding; Ms. Linsa Mathew second (as in the survey file).
3. Target venue and its page limit (the paper is 10 pages). Default: keep 10 pages, IEEE format.
4. Code-availability line (repository link or "available on request"). No default.
5. ResPlan authors and venue: arXiv 2508.14006 is to be looked up; confirm that the reference may be completed from the arXiv page.
6. Base-paper page range: the paper says 892-904, the survey and handoff say 892-902 (the PDF header should settle it; confirm 892-902).

**B. Report, deck and appendix**
7. Appendix B screenshots: the old ones may show the removed "Plan size" slider. New app screenshots are needed from the user (a real browser view). Default: keep the old ones and flag the risk.
8. Which documents take the new title "Generalizing Nested Wave Function Collapse to Structurally-Constrained Architectural Floor-Plan Generation": report and diary already do; paper, survey, deck footers and the guide do not. Default: change none until told.
9. Deck slide 20: confirm the authors and the line that a full IEEE paper is drafted for later submission; confirm the applications wording (slide 16) and the hardware line (slide 15, Ryzen 7 7435HS from `lscpu`).
10. Appendix C and survey: confirm the authors (Alfred Joseph Baju and Ms. Linsa Mathew) and whether the report title page should say Phase I.
11. The deck's build script is not in the project (python-pptx is not installed in any venv). Editing slides 3 and 15 needs either python-pptx installed in `../venv315` or an XML edit. Default: install python-pptx into `../venv315`.

**C. Scope decisions**
12. One door per room (soft rule; risk to reliability): in scope or future work? Default: future work.
13. One thin corridor network across all floors (highest risk): in scope or future work? Default: future work.
14. Re-test the refused mix (2 floors; LIV 1, BED 3, BATH 3, KIT 2, BALC 3) with more seeds? If it passes reliably the split becomes 887 supported / 49 refused, which needs a grid-cache rebuild and new counts in every document. Default: leave 886 / 50.
15. Grid-search speed-up (HANDOFF section 5 item 7): not needed for the cached requests. Default: skip.

**D. Housekeeping**
16. When to commit (the user decides; do not ask again). Commit code only after the full suite and the cache check are clean (they are as of 8 Dec).
17. Whether to keep a short "before the fix" note about the old 2x slowdown in the report and paper (default: yes, one sentence, it shows the cause was found and fixed) and whether the saved figures (Appendix B plans, demo images) stay from the earlier run (default: keep).
18. Confirm the date gap is fine: entries run 26-27 Oct, then 7-8 Dec 2026.
19. Real-browser check of the app (layout, PDF export) is not possible from the terminal; the user should open it once.


### 13.37 8 Dec 2026 (IST): improvements to the generator, quality group first (all uncommitted)

Requested by the user ("first do all of what is mentioned in quality, then coverage, then engineering"). A backup of the project before these changes is in the session scratchpad only. Python: `../venv315/bin/python`.

**Done**
1. **Best of N in the app** (`app.py`, `src/service.py`). New sidebar slider "Candidates to compare (best of N)", 1 to 5, in exact-count mode, for one floor and for several. It generates N layouts from consecutive seeds, ranks them with the independent validator (`service.report_rank_key`: valid first, fewer broken hard rules, higher quality score, less corridor; the API ranking now uses the same function) and shows a table of every candidate. A 90 s budget stops starting new candidates. Checked through AppTest: 3 candidates, 1 floor (quality 84.7, 80.3, 75.6, best kept) and 2 floors (80.0, 79.7, 66.8). Tests: `test_report_rank_key_orders_valid_then_fewer_violations_then_quality`, and a slow AppTest of the table.
2. **One doorway per room** (new `src/door_trim.py`, called last in `multi_floor._generate_building` and in the app's single-floor path). Cause found: `enforce_room_connection_rules` gives every room one connection, but the repair that runs after it opens walls again, so about 30% of bathrooms kept a corridor door next to their ensuite door and bedrooms kept second corridor doors. The pass closes each extra doorway only if no cell that was reachable becomes unreachable (cell-level `validity.check_reachability`; a first version used room-level reachability and cut off 57 cells of a split balcony, caught by `test_multi_floor_generation_with_balcony_does_not_crash`). Result on 4 request types x 5 seeds: rooms off the rule 22 -> 1 (a kitchen that also touches the entrance). Cost about 0.1 s per building. It does not change layouts, so grid choices and the cache are unaffected. The soft rule `one_door_per_room` in `src/constraints.py` was redefined to match (doors, archways and links all count; a bedroom's ensuite bathroom and balcony are exempt); the old definition counted every edge cell and ignored archways, so it was violated almost everywhere. This raises quality scores (about 80 -> 92-98 on the 2-3 floor test requests), so the benchmark and report quality numbers are stale until re-run. Tests: `tests/test_door_trim.py` (4) and one in `tests/test_floorplan_constraints.py`.
3. **Corridors line up between floors** (`src/zoning.py`, `src/multi_floor.py`). Upper floors prefer, among the macro plans that were already acceptable, the one whose corridor overlaps the floor below's most (`preferred_positions["CORRIDOR"]`; first building attempt only, retries stay random). Measured overlap of corridor cells between floors (Jaccard, 8 seeds): medium 2f 0.33 -> 0.44, large 2f 0.26 -> 0.30, large 3f 0.28 -> 0.37; all builds valid; quality unchanged or slightly higher. This is alignment, not a single thin network. One cost: the supported mix 3 floors / 6 bed / 3 bath / 2 kitchen / 2 balcony, seed 1, now fails one hard rule (a kitchen that is not a rectangle) in all 4 building attempts; without the preference it passes. Seeds 2 to 8 pass either way, and 51 other runs of fragile mixes had no failure, so it looks like a fragile mix, not a systematic loss, but it is a known weak point.
4. **Environment/test result:** full suite 269 passed, 2 skipped (7 min 46 s); `prebuild_grids.py --check` 0 to build (cache `2026-10-21a` still valid; nothing above changes grid choices). A 60-mix sample of the fallback requests (every 4th) had no hard-rule failures among the 48 supported mixes (12 were refused mixes, which raise the not-supported error as designed).

**Investigated, not changed**
* **Diversity of large 1-floor requests:** over 40 seeds there are only 7 distinct macro plans up to mirroring on the 11x13 grid (8 with a much wider search that costs 1.6-2.5x the time). The grid is the limit, not the search. A real fix means giving the planner a looser grid, which changes the cache; to be batched with any other grid change.
* **Variable room sizes:** sizes are one value per room type (`zoning.ROOM_SIZE_SUBGRIDS`), used by the grid search, the cache key, the planner and the validator's ratio rules, and are not plumbed through `generate_multi_floor_building`. A spike that changed the bedroom size produced identical plans (the setting is not honoured through the cache path). Doing this properly means a size profile threaded through all of those plus a prebuild per profile (about 9 h each). Not started; needs a decision.
* **The 50 refused mixes:** a sample of 17 (every third) with the refusal lifted all fail, each on several rules at once (rooms_rectangular, corridor_share, bathrooms_flush, corridor_connected). They are structurally over-constrained (two kitchens with 1-4 bedrooms), so more seeds will not rescue them; the earlier "re-test with more seeds" idea is closed (one mix passes with seed 1 by luck). The grid search already tries growth up to 11 before falling back.
* **4 floors:** works technically in a scratch copy (6 bed / 5 bath / 1 kit / 2 balc, seed 1: valid, all floors reachable, 106 s including the grid search). Supporting it means lifting the 1-3 limits in `multi_floor.py`, the app slider and the API, a grid-cache prebuild for the 4-floor requests (several hours; not started) and new tests. Needs a decision.

**Not started:** multiple living rooms, balconies on the ground floor, non-rectangular footprints and room pinning, grid-search speed-up, reproducibility seed table, more trials for E1-E5 and the benchmarks (should be done last, after the code is final).

**Stale and to re-run before the documents are updated:** E1-E5 and the benchmarks (quality scores changed through the doorway rule; B/E timings include the trim), `results/TABLES.md`, `docs/BENCHMARKS.md`.


### 13.38 8 Dec 2026 (IST): session wrap-up, work left, ideas and decisions to take (no code changed in this entry)

Collected in one place so the next session can start from it. Detail of the code work is in 13.35-13.37.

**What this session did (8 Dec)**
1. N-WFC `_weighted_shuffle` made lazy; E1-E5, benchmarks, scorer on/off, 261-request fallback check and app/API smoke test re-run (13.35). Survey passages reworded (`survey_ijera_reworded`). Inputs needed from the user recorded (13.36).
2. Generator improvements, quality group (13.37): best of N in the app; one doorway per room (`src/door_trim.py`, rule `one_door_per_room` redefined); corridor alignment between floors. Full suite 269 passed, 2 skipped; cache check 0 to build.
3. Questions answered in chat (nothing to change in the code): the code part of the project is complete and verified, what remains is documents, the user's inputs and a real-browser check; how to open the app from a terminal (see HANDOFF section 7: `cd` to `nwfc-floorplan`, `source ../venv315/bin/activate`, `streamlit run app.py`); a report that the Generate button was greyed after applying conditions (two sidebar screenshots): **not reproduced** (enabled for 2 floors / 5 bed / 5 bath / 1 kit / 2 balc in a headless run). The sidebar disables Generate for the 50 refused mixes and shows the reason; if it recurs, ask the user for the exact values, restart Streamlit and reload the page.

**Work left to be done (in the order proposed)**
A. Quality, remaining:
  1. Variable room sizes (not started; needs decision D1).
  2. More variety for large 1-floor requests (needs a looser grid, a cache change; decision D3).
B. Coverage (needs decisions D2, D4):
  3. 4 floors; 4. more than one living room; 5. balconies on the ground floor; 6. non-rectangular footprints and pinning a room to a side (fixed constraints).
  The 50 refused mixes are closed: keep refusing (13.37).
C. Engineering:
  7. Grid-search speed-up (plan memo keyed by counts, forced stair and seed; per-candidate submission instead of batches of 8; worker cap above 8 on 16 cores; shared ground-floor plans in the prebuild). Not needed for the 886 cached requests; it matters only if new request types are added. Keep chosen grids identical.
  8. Reproducibility seed table: a table of seed, request, grid, result and time for every figure in the report, paper and deck, so each can be regenerated.
  9. More trials for E1-E5 and the benchmarks: do last, after the code is final.
D. After the code is final:
  10. Re-run E1-E5 and the benchmarks (quality scores changed through the doorway rule; B/E timings now include the door trim), regenerate `results/TABLES.md`, update `docs/BENCHMARKS.md`.
  11. Update every document with the final numbers (list in 13.35 "Left to do" item 1: report `intro.tex`, abstract, conclusion, diary, paper, both surveys, README lines 26-27, 131, 159 and `venv` to `venv315`, deck slides 3 and 15, explainer, guide, Gemini brief), then re-measure the report's blank space. python-pptx must be installed in `../venv315` for the deck.
  12. Weak point to look at if time allows: 3 floors / 6 bed / 3 bath / 2 kit / 2 balc, seed 1 (kitchen not a rectangle in all 4 attempts after the corridor preference).
  13. Commit only when the user says so and every test and run is clean.

**Ideas not yet requested (the "usability" group, plus extras)**
* Export: DXF/SVG/JSON of the plan for CAD tools; a PDF that carries the rule-check summary.
* Edit and regenerate: lock one floor or one room and regenerate the rest; a "regenerate with this seed but another corridor" button.
* Clearer refusals: show the nearest supported mix next to a refused one ("try one kitchen").
* Browser polish: loading progress by floor, a time estimate that uses the cache, a compare view for best-of-N candidates (the table exists, the plans are not shown side by side).
* Research: ResPlan-based ranking of macro plans (untested); origin of the door look-ahead (unrecorded).

**Decisions to take (user)** (defaults apply if the user says "use your judgement")
* D1. Variable room sizes: do it (size profile through grid search, cache key, planner and validator; about 9 h prebuild per profile) or leave as future work. Recommendation: a limited version only (for example a larger "master bedroom"), and only if wanted; otherwise future work. Default: future work.
* D2. 4 floors: lift the 1-3 limits (`multi_floor.py`, app slider, API), prebuild the 4-floor requests (several hours), add tests. Works in a scratch copy (valid, 106 s). Default: not now.
* D3. Looser grid for large 1-floor requests to get more distinct plans (cache change, can be batched with D1/D2 so only one prebuild is paid). Default: not now.
* D4. Multiple living rooms, ground-floor balconies, non-rectangular footprints and pinned rooms: each is a planner redesign and may not reach the reliability of the supported set. Default: future work; describe in the report.
* D5. If any of D1-D3 is accepted, do them together, bump `GRID_CACHE_VERSION` once, run one prebuild, and only then re-run E1-E5 and the benchmarks.
* D6. Is the corridor alignment (not a single thin network) enough to claim "corridors line up across floors", and may the 3f/6/3/2/2 seed 1 weak point stay documented as a limit? Default: yes to both.
* D7. The earlier decisions A1-D19 in 13.36 are still open (paper placeholders, titles, deck confirmations, Appendix B screenshots, when to commit).

**Not changed in this entry:** code, cache, tests, results. Nothing is committed; the project folder holds many uncommitted files (see HANDOFF section 3).


### 13.39 12 Dec 2026 (IST): five colour themes for the app, built from Sanzo Wada's colour dictionary (uncommitted)

Requested by the user: make the UI more pleasing using the two PDFs supplied ("A Dictionary of Color Combinations" HEX sheets and the colour list with names), with a theme picker, two light themes and three dark themes, a dark theme as the default.

**Done**
1. **`src/themes.py` (new, no Streamlit/matplotlib imports).** Five themes, every colour taken from the dictionary or a tint of one of its swatches: dark *Midnight Indigo* (the default; Deep Indigo, Dark Tyrian Blue, Sulpher Yellow, Grenadine Pink), *Deep Forest* (Deep Slate Green, Slate Color, Nile Blue, Calamine Blue), *Plum Ember* (Dusky Madder Violet, Violet Red, Ivory Buff, Yellow Orange); light *Ivory Sage* (tinted Sulpher Yellow, Mineral Gray, Slate Color, Dusky Green) and *Seashell Rose* (tinted Seashell Pink, Dark Tyrian Blue, Carmine Red, Antwarp Blue). A theme holds page colours and figure colours (a fill per room type, wall, door, dashes). `theme_css(theme)` builds the stylesheet; `contrast_report` gives WCAG contrast ratios. All text pairs are at least 4.5:1 (accent and door colours at least 3:1) and every room label is at least 4.5:1 on its fill; one Plum Ember staircase fill (4.33) was lightened after this check.
2. **`app.py`.** A "Theme" selectbox at the top of the sidebar (dark themes first, with a colour-chip preview and the swatch names). It is an `st.fragment`, so changing theme recolours the page without re-running the app; a plan already on screen stays and keeps the colours it was drawn with until the next Generate. `st.dataframe` and `st.json` (a canvas and a react widget that CSS cannot recolour) were replaced by `show_table`, a themed `st.table` (a missing value shows an en dash; a lone hyphen was read as a markdown bullet). `.streamlit/config.toml` (new) sets the dark first-paint colours so there is no white flash.
3. **`src/visualize.py`.** `render_floor_plan(..., palette=None)`: with a palette the figure gets the theme's background, room fills, wall/door/dash colours and label colours, and fonts, line widths and markers are scaled with the figure width (a 34-tile floor is about 30 in wide and was shown about 7 in wide, so labels were a few pixels tall). With no palette nothing changes, so the report figures, API PNGs and experiments are identical to before.
4. **Tests.** New `tests/test_themes.py` (24 tests: five themes, three dark and two light, dark default, valid hex, contrast, label readability, CSS content, themed figure background, unchanged default figure, text scaling, and an AppTest of the picker). `tests/test_service.py`: the best-of-N AppTest now reads `at.table[0]` (was `at.dataframe[0]`). Fast suite 256 passed, 2 skipped; the edited slow test passes. The full suite was not re-run.
5. **Checked in a real browser** (headless Chromium through Playwright, installed in the scratchpad, not in the project): all five themes with a 2-floor plan generated, the dropdown open, sliders, radios, checkboxes, alerts, tabs, tables, progress bars and help icons. Defects found and fixed this way: the info alert kept a dark background in light themes, the widgets are react-aria and not baseweb in Streamlit 1.68 (first selectors matched nothing), a stray accent bar over alert text, thick slider tracks, a radio highlight over its whole label, the progress-bar fill colour, faint help icons, and an `UnboundLocalError` of my own (`cols` used before it was defined) in `render_floor_plan`.

**Known limits.** The CSS targets Streamlit 1.68's markup (`data-testid` attributes and a few structural selectors); a different Streamlit version may need the selectors revisited. The Streamlit settings menu (theme choice in the three-dot menu) is independent of this picker. A plan keeps its colours until regenerated. The corridor label can sit over a neighbouring room (the label goes at the corridor's centre of mass; unchanged, not caused by this work). The PDF export uses the figure as drawn, so it carries the theme's colours (dark background on a dark theme).

**Not changed:** generation code, the cache, results, the report, paper and deck.


### 13.40 12 Dec 2026 (IST): ideas 1-7 built: plan persistence, SVG/JSON export, nearest-mix hints, compare view, share codes, room areas, reproducibility table (uncommitted)

Requested by the user ("do 1-7 now"), from the idea list given after the theme work. Ideas 8-10 (limited variable room sizes, re-run E1-E5 and update the documents, the corridor-label fix) were not started, as agreed.

**Done**
1. **The plan stays when any widget changes.** `app.py` now stores the generation result in `st.session_state["result"]` and draws it with `show_result` on every run; every sidebar widget has a key. Generation runs only on Generate (or on a share-code load), the independent rule check is computed once per candidate, and figures, SVG, PDF and JSON bytes are cached by `st.cache_data`, so a theme change redraws without regenerating. The theme picker is no longer an `st.fragment` (a fragment could not redraw the kept plan). Checked: AppTest asserts the same result object survives a theme change and a scale change; checked in headless Chromium too.
2. **Export.** An SVG download for each floor (`src/exports.py`, text kept as text) and a JSON download for the whole building (schema `nwfc-floorplan/1`: request, seed, share code, schematic notice, per floor the tile ids, the room type of every cell, rooms with cells, bounding box, area in cells and m2, connections, and the check summary). The PDF download stays.
3. **Nearest-supported-mix hints.** `src/suggest.py`: `refusal_reason` is the one definition of "refused" (now used by the app, replacing its inline checks); `alternatives` searches one or two small changes (counts by 1 or 2, floors by 1), never drops a requested bedroom, bathroom or kitchen, and sorts by distance. A refused mix shows buttons such as "Try 1 kitchen instead of 2" that fill in the counts. Test: all 50 refused mixes in `data/unsupported_requests.json` are refused, and every suggestion offered is itself supported (all 50 get at least one suggestion).
4. **Compare view for best-of-N.** Below the ranked table, one thumbnail per candidate with its seed, quality, broken hard rules and corridor share, a floor chooser for multi-floor buildings, and a "Show this one" button that switches the plan, the code and the address.
5. **Share codes.** `src/sharecode.py`: `NWFC1-f2b3a3k1l1c0e0-945501-Q` (floors, bedrooms, bathrooms, kitchens, living rooms, balconies, second entrance, seed, check letter) or `NWFC1-rand-<seed>-<letter>` for Random mode. `decode` applies the same limits as the generator and refuses mistyped or impossible codes with a plain message. The app shows the code under every plan and puts it in the page address (`?code=...`); opening that address generates the same layout, and a "Load a share code" box does the same (it resets the options to their defaults so the code reproduces the layout). A code from Random mode is written in exact form with the final seed, because the fresh-layout retries change the seed.
6. **Room areas.** Sidebar "Plan display": metres per tile (default 0.30) and "Show room areas on the plan"; `render_floor_plan(..., tile_size_m=...)` writes the area in m2 under each room name, and the area breakdown shows m2. The JSON export always carries `area_m2`. The corridor label still lands over the living room in some plans (idea 10, not fixed).
7. **Reproducibility seed table.** `experiments/reproducibility_table.py` regenerates all ten building figures of the report appendix and the paper (seeds 11, 498637, 28010, 186819, 199653, 555454, 601049, 906820, 947345, 821522) from the requests in their captions and validates them: all ten pass every hard rule, counts as requested, all floors reachable, 5 to 12 s each (seed 11: 1.4 s). Output: `results/reproducibility_table.csv`, `docs/REPRODUCIBILITY.md` (also lists the seed rule of every experiment script). **Finding:** regenerating seed 498637 today gives the figure's ground floor as a left-right mirror image (same room arrangement), so the figure files, drawn by earlier app versions, are examples rather than bit-exact reproductions; the report and paper were not changed. Same request and seed give the same building on every run of the same code, which is what share codes need (tested).
8. **Theme CSS.** `st.code` (the share code) is recoloured per theme (it stayed dark in light themes).

**Tests.** New `tests/test_sharecode.py`, `tests/test_suggest.py`, `tests/test_exports.py`, `tests/test_app_state.py` (7 AppTests: persistence across a theme and scale change, downloads offered, loading a code, a mistyped code, a link with a code, a refusal hint, choosing another candidate), `tests/test_reproducibility_table.py`; one CSS test added to `tests/test_themes.py`. Full suite (fast and slow) 339 passed, 2 skipped on 12 Dec (the run began before one assertion in `tests/test_suggest.py` was tightened to all 50 refused mixes; that file was re-run and passes)

**Checked in a real browser** (headless Chromium, Playwright in the scratchpad): a 2-floor best-of-3 with areas on; the compare view; a theme change keeping the plan; "Show this one" changing the code and the address; the SVG and JSON downloads (valid files); a code typed into the box; reloading the address with the code; the light-theme code block after the fix.

**Known limits.** A share code assumes the default options (Layer 2 on, scorer on, repair on); the app warns when a plan was made with others. Codes reproduce layouts for the current code and tile set only; a change to the generator changes what a code produces. The query-parameter link is read once per browser session. The one-floor app route (`_generate_single_floor`) differs from the library route used by the reproducibility table. DXF export was not built (not requested).

**Not changed:** generation code, the cache, results, the report, the paper and the deck.


### 13.41 12 Dec 2026 (IST): generation always within 60 s, and layouts never repeated (uncommitted)

Requested by the user: "the output must be made faster; runtime must never in any case exceed 1 minute; all generations must be unique and never repeated."

**What was slow (measured before the change).** A sequential sweep of 40 supported requests (heavy ones plus a random sample, cached grids, one seed each): median about 7 s, but 33 s for 3 floors / 4 bed / 6 bath / 1 kit / 2 balc and 62 s for 2 floors / 3 bed / 2 bath / 2 kit / 3 balc. Streamlit is threaded, so candidates for best-of-N and the fresh-layout retries ran one after another (`parallel.run_parallel` falls back to sequential in a threaded host); the first attempt of a building had no deadline; a request whose grid was not cached (0 bedrooms, 0 kitchens, several living rooms, ...) started a grid search of up to 120 s plus 120 s; best-of-N allowed 90 s.

**What was built**
1. **`src/timed_generation.py` (new).** `WorkerPool`: long-lived spawned worker processes (8 on this 16-core machine), warmed with the tile set and scorer. `generate(pool, job, want, fixed_seed, budget, store)`: runs candidate seeds on all idle workers at once, takes the first candidate that passes every hard rule and is new, and kills the rest. At the deadline busy workers are killed and replaced, so the call cannot run past it; time spent waiting for a worker counts. An uncached grid is searched by one worker for at most 20 s (`plan_shared_grid(time_budget=...)`, `grid_is_cached` added to `src/multi_floor.py`).
2. **`src/single_floor.py` (new).** The app's inline one-floor pipeline moved out unchanged, so workers can run it (same seed, same plan).
3. **`app.py`.** `run_generation` now calls `generate`; the deadline is `generation_budget` (60 s minus 3 s minus 1.3 s per figure to be drawn, between 30 and 50 s); the pool and the layout record are `st.cache_resource`; PNG drawing is capped to 2000 px wide, and the PDF, SVG and JSON are built when their button is clicked (Streamlit callable `data`). Test hook: `NWFC_TIME_LIMIT_SECONDS`. The old sequential retry code, `MAX_FRESH_TRIES`, `FRESH_TRY_BUDGET` and `BEST_OF_BUDGET` are gone.
4. **No repeats.** `LayoutStore` (JSON lines in `~/.cache/nwfc-floorplan/layout_history.jsonl`, override `NWFC_HISTORY_FILE`; shared by sessions, kept between runs; vectorised mirror-aware distance). Random-seed results are never identical to a layout shown before for the same request; a candidate that also differs by at least 10% is taken at once, otherwise the most different found is taken after 12 s; if every attempt repeats (24 in a row) nothing is shown and the app says why. A typed seed or a share code is reproduced as asked. The app shows how different the new layout is from the closest earlier one.
5. **API.** `NWFC_API_TIME_LIMIT_SECONDS` (default 55): `/generate` stops waiting and returns the candidates that finished, or 503. A worker that is already running cannot be killed there (it is a `ProcessPoolExecutor`), so a later request can still queue behind it; the app's own pool does not have this limit.
6. **`tests/conftest.py`** points the tests at a temporary layout record.

**Measured after.** Library, 8 workers: one valid new layout in 2 s (1 floor small), 6 to 10 s (2 and 3 floors heavy); the two sequential tail cases above took 36 s (2f 3/2/2/3 balc) and 14 s; a 2 s deadline returned in 2.0 s and the pool kept working. Real app in headless Chromium: 3 floors 6/1/6, click to finished page 12 to 14 s (engine 8 to 10 s), five random runs gave five different layouts; worst case (3 floors, 8 bed, 8 bath, 3 balconies, best of 5, areas on) 21 s click to page (engine 11 s, drawing 8 figures 10 s, which `generation_budget` subtracts in advance); a small request clicked 8 times in a row, 3 to 15 s, with the novelty falling from 28% to 6%.

**Finding the user should know.** This generator admits few visibly different layouts for small requests: for 1 floor, 3 bed, 3 bath, 1 kitchen, 60 seeds gave 4 layouts that differ by at least 10%, 9 by 5%, 34 that differ at all (1 floor, 1 bed, 1 bath: 10 at 10%, 28 at all; 2 floors, 5/5/1/2: 29 at 10%, 56 at all). So "never repeated" can be kept strictly (never identical) but not at a 10% difference for ever: a small request used many times shows less and less different layouts and finally none. Widening this needs more variety in the generator (for example variable room sizes, idea 8), not a different check.

**Tests.** New `tests/test_timed_generation.py` (17: the record, persistence, mirrors, fixed seeds, never-identical random results, a nearly exhausted request, deadline and recovery, waiting counts), two AppTests in `tests/test_app_state.py` (two random generations differ; a 4 s limit stops and says so), one API test (503 at a 2 s limit). Full suite (fast and slow) 359 passed, 2 skipped on 12 Dec

**Known limits.** The deadline guarantees the generation part; drawing a very large page adds up to about 10 s, which `generation_budget` subtracts in advance. Typing the seed gives that exact layout even if shown before. The layout record grows (about 0.5 KB per layout, 4000 per request at most). The record is per machine, not per user.

**Not changed:** the generator's algorithms and layouts for a given seed, the grid cache, results, the report, the paper and the deck.


### 13.42 12 Dec 2026 (IST): corridor label fixed; variety tried and not adopted (uncommitted)

**Corridor label (idea 10).** `src/visualize.py` put each room's label at the centroid of its cells, so a bent corridor was labelled on the living room it wraps around. Measured before the fix (6 seeds of a 2-floor 3/3/1 building): 8 of 78 rooms had the centroid outside the room, all of them corridors (146 to 209 cells). New `_label_cell(members)`: the label goes to the thickest cell of the room (distance from the room's edge by breadth-first search; ties go to the cell nearest the centroid), so it always sits on a cell of its own room. Tests: `test_every_room_label_sits_on_a_cell_of_its_own_room`, `test_label_cell_is_inside_an_l_shaped_room` in `tests/test_exports.py`. Only the label position changes; layouts do not.

**More variety (idea 8): measured, not adopted.** First tried the cheap route, a longer shortlist of macro plans and more candidates in live generation (60 fixed seeds, three requests, settings: shortlist 12 x1 candidates [current], 40 x1, 40 x2, 100 x3). Layouts differing by at least 10% / differing at all / passing every hard rule / mean seconds: 1 floor 3/3/1: 5/39/46/2.0 (current), 5/39/46/2.1, 5/34/49/3.0, 4/32/50/3.9; 1 floor 1/1/1: 11/28 (current), 14/35, 12/33, 11/34, all 60 valid; 2 floors 5/5/1/2: 27/57/60/9.8 (current), 27/57/60/8.7, 16/56/60/13.7, 15/44/49/22.9. More search does not add variety and costs time, so the knobs were removed again. The remaining cause is that room sizes per type are fixed (`ROOM_SIZE_SUBGRIDS`) and sized from the share rules (bedrooms from the bedroom share, kitchen and living room from their caps in `_balance_sizes`), and all layouts come from the same cached grid. Variable room sizes would change the planner's inputs, so: every seed would give a different layout than today (share codes `NWFC1-...`, the reproducibility table, the report and paper figures and every re-run experiment would change), the room sizes sit exactly on the share rules, and the earlier lesson in `compute_room_sizes_and_grid` (bigger or odd sizes made placement far less reliable) applies. Judged not worth the risk now; left as future work. **Decision for the user:** do it later as its own step, with a new share-code version (`NWFC2`).

**Checks.** Fast suite 324 passed, 2 skipped, 37 deselected (slow) on 12 Dec; full suite (fast and slow) 361 passed, 2 skipped (13 min 45 s) after the documents were edited.

**Benchmarks re-run.** `src/zoning.py` and `src/constraints.py` changed after the 7 Dec runs (logbook 13.37), so `experiments/benchmarks.py` B, C, E and versions were re-run (A and D use only `src/nwfc.py`, unchanged since 7 Dec, and E1 to E5 in `data/generated/` also use only that module, so they stand). Results in the next entry once finished.


### 13.43 12 Dec 2026 (IST): benchmarks re-run, tables, paper and report brought up to date (uncommitted)

**Re-run (clean, nothing else running; a first attempt overlapped with a stray earlier run and was discarded).** `experiments/benchmarks.py` B, C, E and versions on 12 Dec 2026 (Python 3.15.2, 16 CPUs, commit `d304b66` plus the uncommitted work); `experiments/scorer_ablation.py` re-run; `make_report.py --write` rebuilt `results/TABLES.md`. A, D and E1 to E5 were not re-run: they use only `src/nwfc.py`, unchanged since their 7 Dec runs.

**Results (compared with the 7 Dec tables).**
* B: all seven requests pass every hard rule in 10 of 10 buildings (was 80% for large 2f and dense 2f on 18 Oct); times 1.1, 1.6, 2.0 s (1 floor), 8.0, 10.5, 3.9 s (2 floors), 10.5 s (3 floors) (p95 up to 20.6 s); quality 92 to 98 (was 72 to 78); corridor max (mean) 17% to 23%. Times are a little higher than on 7 Dec (0.9, 1.4, 1.8, 5.9, 9.4, 3.6, 8.2 s) because of the 8 Dec generator work.
* C: L2 exact counts break 1.0 (1f) and 5.9 (2f) hard rules per plan; L3 passes all; times 1.6 s (L3, 1f) against 1.8 s (L2); 7.9 s against 6.1 s (2f).
* E: reproduction 20/20 everywhere; distinct layouts small 1f 85%, medium 1f 90%, large 1f 45%, medium 2f 90% (95% on 7 Dec); up to mirroring 55, 80, 30, 90%.
* Versions: shipped 0% pass, 5.7 to 21.1 violations, 20% outright failures on large 2f; checkpoint 0%; current 100% on all five requests, 1.0 to 8.2 s.
* A (from the 7 Dec run, now quoted correctly): edge matching only, N-WFC/WFC time ratio 1.42 (7x7), 1.17 (19x19), 1.00 (46x46); Layer 2 on 0.86 to 0.95 from 10x10 up (9.1 s against 10.6 s at 46x46); memory 5.2 to 5.6 MiB against 0.3 to 7.2 MiB.
* Scorer on/off (4 requests x 20 seeds): identical layouts in all 80 pairs, all pass; quality 97.0, 96.2, 92.4, 96.2; the scorer adds 4% to 22% time (0.9/1.1, 1.3/1.5, 6.1/6.4, 6.9/7.2 s).

**Documents updated to these numbers.**
* `docs/BENCHMARKS.md`: rewritten from `results/TABLES.md` (it was the 18 Oct version: N-WFC 2x slower, 80% passes). The stale-test note was dropped from README (the suite passes).
* `README.md`: headline results, test-time line.
* `paper/paper.tex`: abstract, baseline-comparison text and both timing tables, constraint-level table, pipeline and version tables and text, diversity text and table, scorer table and text, application description (parallel workers, 60 s limit, no repeats, themes, exports), 60-second sentence in the grid-search paragraph, test count (363), Python 3.15, the 8-of-10 remark, conclusion; figure `paper/figs/wfc_vs_nwfc.png` replaced by `results/exp_a_wfc_vs_nwfc.png` (time only, two panels). Compiles with tectonic, now 11 pages (was 10).
* `report/intro.tex` and `report/abstract.tex`: the same results, tables and statements (baseline table, levels, pipeline, versions, diversity, scorer, key findings, conclusion, Python 3.15, 60 s sentence); figure `report/wfc_vs_nwfc.png` replaced. Compiles, now 55 pages (was 54): check page breaks before submitting.

**Not updated (they describe the deck as presented in Oct, still say N-WFC is about 2x slower, 80%, 0.6 to 6 s, 258 tests):** `docs/NWFC_Project_Presentation.pptx/.pdf`, `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/` and its PDF, the survey copies, `report/Project_Diary.tex`. Report "Room Shares" (20 seeds, large 2f) and the first-request grid-search timings were not re-measured. No numbers or references were added beyond the measured ones.


### 13.44 13 Dec 2026 (IST): working software, performance and research evaluation completed against the supported scope (uncommitted)

**Request.** "Complete the working software, performance and research evaluation to 100% before continuing with the rest. Make sure future work and ideas are not implemented but referenced." Future work is therefore only listed, with reasons and costs, in the new `docs/FUTURE_WORK.md` (F1 to F20); nothing from it was built.

**Working software.**
* `experiments/e2e_browser_check.py` (new, 17 checks, headless Chromium through Playwright, which is not a project dependency): first load; random mode within the limit; a second click gives a different layout; the same typed seed on two separate pages gives the same share code and identical JSON; counted rooms equal the request; PDF has one page per floor; SVG is well formed; a `?code=` link rebuilds the building; a refused mix disables Generate and offers alternatives; five themes render with five backgrounds; best-of-N compare view; three browsers generating 3-floor 6/6 buildings at once. Result on the final code: 17 of 17. In an earlier run of the same check the three-browser case missed once (one of three never showed a page within 90 s, cause not recorded because the worker did not log what the page showed); the worker now records the page's alert text; 27 further concurrent generations in 9 rounds and a repeat of the whole check all passed (38 of 39 concurrent generations overall).
* `experiments/api_live_check.py` (new, 17 checks, standard library only) against a running API: health, valid result with the schematic notice, same seed same building, repeats avoided, 422 for out-of-range or refused requests, a heavy 3-floor 6/6 request within the limit, four simultaneous requests, an overload test (five slow uncached requests plus one ordinary one: every request answered within the limit, 200 or 503), and a quick ordinary request afterwards. Result: 17 of 17.
* **Defect found by the overload test and fixed:** `ProcessPoolExecutor` cannot stop a running task, so slow requests kept the API's workers busy after their 503 and starved the next request. New `src/killable_pool.py` (`KillableExecutor`: spawned workers, a task past its deadline is stopped by killing its worker, which is replaced; waiting tasks are served round-robin over requests); `src/api.py` uses it; `src/service.py` passes a deadline and a group per request. Six tests in `tests/test_killable_pool.py`, one in `tests/test_api.py`. Under overload every request is answered within the limit and the server recovers (3 s for an ordinary request afterwards); an ordinary request sent during the overload can still get a 503 (listed as F20).
* **Defect found by the full suite and fixed:** the novelty value shown for a layout was measured against other candidates of the same batch that were never shown, so it could read below 1.0 for the first layout (a timing-dependent failure of `test_a_new_layout_is_preferred_to_a_barely_different_one`); novelty is now measured against the shown record and the layouts returned with it (`src/timed_generation.py`).

**Performance and the supported space (`experiments/full_space_sweep.py`, `results/FULL_SPACE.md`).**
* First attempt, library, no retries, every one of the 886 then-supported requests x 3 seeds (2,658 buildings): 91.3% pass every hard rule (84.1% one floor, 93.3% two, 91.1% three); mean 14.7 s per attempt with eight attempts running at once.
* App path (one click, 50 s engine budget, one request at a time), all 886: 844 returned a rule-passing layout; 42 did not (34 returned a layout that broke a rule, 8 nothing before the deadline). **Real finding:** these were requests with few rooms spread over 2 or 3 floors (for example 3 floors with 1 bedroom and 1 bathroom: a floor with one room has a corridor of 62.5% against the 24% cap) and a few very heavy mixes. A recheck with new seeds failed 41 of the 42 again; the 42nd passed once and then hit the deadline in 2 of 8 further clicks.
* Decision (same method as the 23 Oct refusals): all 42 refused. `data/unsupported_requests.json` now has 92 mixes (50 + 42; `full_space_sweep.py refuse`, which also records the 42nd's extra evidence); **844 requests remain supported**. The refusal message no longer says "try one kitchen"; `tests/test_suggest.py` and `tests/test_app_state.py` follow the new list (the app's default 2-floor 1/1 mix with two kitchens now suggests 2 bedrooms).
* Two full passes through the app's path over the 844 supported requests (different random seeds): 844 of 844 returned a rule-passing layout each time; mean 8.1 and 8.2 s, median 6.9 s, p95 16.7 and 17.2 s, slowest 48.4 and 43.5 s; none over 50 s. A single library attempt passes 95.7% of buildings on these requests (2,423 of 2,532), so the retries are what make the guarantee.
* Outside the cache (80 sampled requests the UI accepts: no bedroom, no bathroom, no kitchen, several living rooms): 38 rule-passing layouts, 16 layouts that break a rule, 26 nothing; mean 33.2 s, the limit never exceeded (slowest 50.1 s engine time). The guarantee there is the time limit only (F19).

**Research evaluation, larger trial counts (one machine, idle, 12-13 Dec; `benchmarks.py --scale`).** A 40 trials per configuration, D 24, B 30, C 60, E 60 seeds, versions 30; scorer on/off 4 requests x 60 seeds; room shares 60 seeds (`experiments/room_shares.py`, now with balconies and staircase). Results: B all seven requests 100% rule-passing, 1.0 to 1.8 s (1 floor), 3.6 to 11.9 s (2 and 3 floors), p95 up to 25.6 s, quality 93 to 98, corridor max 17% to 23%; C L2 breaks 1.0 (1 floor) and 5.7 (2 floors) hard rules per plan, L3 none; N-WFC/WFC time ratio with edge matching only 1.44 (7x7), 1.18 (19x19), 1.03 (46x46), with Layer 2 0.97 (7x7), 0.91 (10x10) down to 0.82 (46x46); memory 5.2 to 5.6 MiB against 0.3 to 7.2 MiB; D 5% tile set N-WFC 88% (3 of 24 failures), curated 16 tiles 0%; E same seed same layout 60 of 60, distinct layouts 60%, 60%, 23%, 62% (small 1f, medium 1f, large 1f, medium 2f; the share falls with more seeds, 85/90/45/90% at 20), up to mirroring 37, 38, 15, 62%; versions: shipped 0% (6.1 to 18.9 hard violations; 37% outright failures on large 2f), current 100% in 0.9 to 6.3 s; scorer: identical layouts in all 240 pairs, quality 96.5, 96.5, 92.4, 96.5, scorer adds 5% to 11% time. Room shares (large 2-floor request): corridor 20.1 to 23.8% (floor 1) and 14.9 to 23.7% (floor 2), kitchen 11.2 to 14.6%, bedrooms 38.9% and 33.2%, balconies 7.0 to 21.3%. E1 to E5 in `data/generated/` use only `src/nwfc.py` (unchanged since 7 Dec) and are superseded by benchmarks A and D; not re-run.

**Documents updated.** `docs/BENCHMARKS.md` (tables and text), `docs/FUTURE_WORK.md` (new), README (headline results, supported/refused counts, known limitations, one-doorway sentence corrected, run commands), `docs/ARCHITECTURE.md` (killable pool), `paper/paper.tex` (still 11 pages: setup, baseline text and both tables, tile-size and level tables, pipeline and version tables, diversity, shares, scorer, supported-range section rewritten with the sweep, refused-mix table, limitations, conclusion), `report/abstract.tex` and `report/intro.tex` (same; 56 pages, was 55: check page breaks before submission). Future work in paper and report now refers to `docs/FUTURE_WORK.md` and no longer lists one door per room (done 8 Dec).

**Not updated (still October numbers, to be done next as agreed):** `docs/NWFC_Project_Presentation.pptx/.pdf`, `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/` and its PDF, the survey copies, `report/Project_Diary.tex`. Paper placeholders that need the user, Appendix B screenshots and the commit also remain.

**Checks.** Full suite (fast and slow) 368 passed, 2 skipped on 13 Dec (10 min 47 s) on the final code, after one earlier run with one failure (the novelty defect above) and one stale-assertion failure (the default refused mix, fixed in the test). Live checks on the final refusal list and pool: API 17 of 17, browser 17 of 17. Nothing is committed and nothing is running in the background.


### 13.45 13 Dec 2026 (IST): Phase 1 and Phase 2 (decision of the user; uncommitted until the commit that follows)

**Decision.** "Let the October numbers remain as they are. We will group them together and term them Phase 1 numbers and reports. Changes to the project since November will be Phase 2 numbers and reports. Older reports may be as they are while we create new reports without touching the old ones." Recorded in `docs/PHASES.md`.

**What was done.**
* The Phase 1 documents were not touched (deck, presentation guide, Gemini brief, explainer, survey, diary were never edited). The report and the paper had been edited in place on 12-13 Dec (logbook 13.43, 13.44): those edits were undone. `report/intro.tex`, `report/abstract.tex` and `paper/paper.tex` were restored from the copies taken before the 12 Dec edit, and the October figure was recovered from the 26 Oct preview PDF and put back as `report/wfc_vs_nwfc.png` and `paper/figs/wfc_vs_nwfc.png`. Checked: the recompiled `report/Main.pdf` has 54 pages and its text is identical to `report/Main_preview.pdf` (26 Oct), the paper has 10 pages. (The October figure in the paper directory is assumed to have been the same image as the report's; the paper's own October PDF was overwritten on 12 Dec.)
* The edited versions moved to `phase2/paper/` (11 pages) and `phase2/report/` (56 pages), both compile. Statements in 13.43 and 13.44 that the paper and report were updated "in place" now refer to these Phase 2 copies.
* Living documents (README, BENCHMARKS, ARCHITECTURE, HANDOFF, logbook, change overview, change log, FUTURE_WORK) stay current and describe Phase 2.
* Commit rule recorded in `docs/HANDOFF.md`: Phase 1 documents are never edited again.


### 13.46 13 Dec 2026 (IST): everything except the paper and the reports completed; Phase 1 restored; Phase 2 data pack collected (uncommitted)

**Request.** "Leave the paper and report aside for the moment. We will get to it at the final stage. Rest everything has to be completed. Make sure all data necessary for the report is collected. Data from my end will be given at a later point of time. Also make sure all documents and reports before November are left unchanged. Any changes made (aside from the changes in the handover and logs) will be undone. Collect Phase 2 data for the preparation of the final report. Complete all benchmark tests. All of the project except reports and paper must be over."

**Reading of the request.** The paper, the report and the Phase 2 versions of the deck, guide, brief, explainer, survey and diary wait for the final stage (they need the user's data). Everything else (software limits, every benchmark, the data pack) is finished here; everything dated before November is restored.

**Pre-November files restored (Phase 1).** `README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md` and the whole of `results/` are back to their `d304b66` (October) state (`git checkout d304b66 -- ...`); the December versions moved to `phase2/docs/` (README, ARCHITECTURE, BENCHMARKS, REPRODUCIBILITY) and `phase2/results/` (all December CSVs, plots, `TABLES.md`, `FULL_SPACE.md`, `environment.json`). `results/prebuild_2026-10-21.log` and `results/scorer_ablation_2026-10-23.txt` stay in `results/`. `git diff --name-status --diff-filter=MD d304b66 -- report paper survey results README.md docs/ARCHITECTURE.md docs/BENCHMARKS.md docs/PRESENTATION_GUIDE.md docs/GEMINI_VIDEO_BRIEF.md docs/explainer` and the deck, and `git diff 191ee5c` on `report paper survey docs/explainer`, the deck, the guide and the brief, list nothing. The experiment scripts write to `phase2/results/` (`NWFC_RESULTS_DIR` overrides; E1 to E5 to `phase2/results/e1_e5/`). `report/wfc_vs_nwfc.png` and `paper/figs/wfc_vs_nwfc.png` are the October figure recovered from the 26 Oct preview PDF (the assumption that the paper used the same image is recorded in `docs/PHASES.md`). **Not recoverable:** the October 23 `results/exp_scorer_ablation.csv` (its text summary remains) and the 27 Oct contents of `data/generated/` (overwritten on 7 Dec by a re-run of E1 to E5, before the two-phase decision).

**Scope closed (software complete).**
* Every building needs at least one bedroom, one bathroom and one kitchen: the app inputs have a minimum of 1, the API answers 422 (`bathroom`, `kitchen` `ge=1`), `suggest.refusal_reason` explains it, share codes with 0 of them are refused (`src/sharecode.py`). The 80-request sample outside the cache (13 Dec) showed why: no bedroom 0 of 20 passed, no kitchen 8 of 20, no bathroom 11 of 20.
* One living room per floor; a one-floor house may have 1 to 4 (was 0 to 12 in the app). `multi_floor.MAX_LIVING_ROOMS_ONE_FLOOR`, `unsupported_reason` reads five-field entries (any living-room count) and six-field entries (`[floors, bed, bath, kitchen, balcony, living rooms]`, that count only).
* One-floor living-room sweep (`full_space_sweep.py living`, 306 requests, cold grid cache): 299 passed, 7 failed (mean 9.6 s, slowest 50.03 s); recheck with new seeds: 6 failed again, 1 passed; that one (1 floor, 5 bed, 7 bath, 2 kit, 4 liv) clicked 8 more times: 3 passed, 5 did not. The 7 are refused as six-field entries. Second pass over the 299: 299 of 299 passed, mean 8.8 s, p95 15.2 s, slowest 47.4 s. **Supported: 844 + 299 = 1,143 requests; `data/unsupported_requests.json` holds 99 entries** (92 five-field + 7 six-field); `tests/test_suggest.py` follows (99).
* The library still raises ValueError for the listed mixes and counts above the limits but leaves "at least one" to the app, API and share codes.

**Defects found by the final checks, fixed.**
* **API 503 when a small request runs out of layouts** (found by the new latency measurement: 7 of 15 sequential requests for a 2-bedroom house answered 503, because the 10%-different layouts were used up). `service.generate_candidates(relax=..., stats=...)` now returns the most different layout that is not identical to a returned one; the API answers **409** when every layout generated is identical to one already returned, and 503 only when nothing finished. Two service tests, two API tests, two live checks.
* **Overload fairness (F20).** `KillableExecutor` now (1) serves the waiting request that has used the least worker time, (2) stops the longest-running task (over `hog_seconds` = 25 s) when every worker is busy and a request with no task has waited `starve_seconds` = 2 s (`Preempted`, a `TimeoutError`). Pure round-robin was measured first: an ordinary request sent during an overload of five heavy requests was answered only at the 55 s limit; with least-used-first it was answered in 6.7 s (before the pool: 503). Tests: preemption (2), least-used-first (1), existing round-robin test kept.
* **The page froze when 2 or more living rooms were chosen** (found by the new browser check): `app.py` called `zoning.compute_grid_size_for_rooms` on every rerun for its "Auto-sized grid" caption; for a request with no cached grid that ran a grid search in the page's own thread (9 to over 100 s, the server unresponsive); multi-floor totals did the same. The caption now shows the grid the generator really uses and only when it is cached (`multi_floor.grid_is_cached`, `plan_shared_grid`). `tests/test_app_state.py` has a regression test (old code: 18.8 s for one such rerun).
* The browser check's "plan image shown" step raced the image's arrival (now waits up to 15 s); the overload step of the API check used uncached no-kitchen mixes, which are no longer accepted (now five requests of 16 three-floor candidates plus an ordinary one).

**Data pack for the final report (`phase2/results/`, index in `DATA_INDEX.md`).** Benchmarks A to E, versions, scorer on/off and room shares (12-13 Dec, larger trial counts, see 13.43 and 13.44); whole-space sweeps and `FULL_SPACE.md` (sections 1 to 5); `failure_breakdown.csv` (hard rule broken in each of the 232 first-attempt failures, rebuilt from the same seeds with the refusal list switched off; a building can break several rules: `rooms_rectangular` 124, `corridor_share` 114, `bathrooms_flush` 75, `bathroom_contacts` 10, `bathrooms_uniform` 9, `balcony_on_exterior` 8, `bedroom_ratio` 8, `building_room_counts` 8, `corridor_connected` 6, `living_minimum` 5, `stairs_corridor_only` 2, `kitchen_isolated` 1, `living_on_edge` 1); E1 to E5 re-run on the current code (`e1_e5/`: N-WFC / WFC time ratio 1.61 at 5x5 falling to 1.01 at 46x46; no backtracking in 75 runs; reduced tile set 14 of 20 generated, subcomplete 20 of 20 and 100% constraint satisfaction with Layer 2; five case studies, three without an unreachable cell; ablation table); `api_latency.csv` (REST API, 4 workers: 1 floor 2/1 mean 2.8 s; 2 floors 4/3/1 mean 11.4 s, p95 17.7 s; 3 floors 6/6/2 mean 13.5 s, p95 19.5 s, slowest 39.2 s; 4 concurrent medium requests mean 20.3 s, all answered within the 55 s limit); `resource_usage.csv` (API tree 200 MiB idle, 207 MiB peak; app pool of 8 workers 405 MiB idle, 420 MiB peak); `environment_full.json` (AMD Ryzen 7 7435HS, 16 CPUs, 16 GB, Python 3.15.2, package versions, tile set 1,968 tiles, scorer, grid cache 936 prebuilt entries, commit and dirty-file count); `code_metrics.csv` and `tests_inventory.csv`; `reproducibility_table.csv`. `phase2/screenshots/` holds 13 files (first load, a 2-floor building in each of the five themes, share link, compare view, refused mix with alternatives, JSON/PDF/SVG exports) with a manifest of request, seed and share code. `prebuild_grids.py --check`: 0 requests to build.

**Documents.** Phase 2 only: `phase2/docs/README.md`, `ARCHITECTURE.md`, `BENCHMARKS.md` (new section "Whole-space and supplementary measurements"), `docs/FUTURE_WORK.md` (F19 and F20 moved to a "closed" table; scope rewritten), `docs/PHASES.md` (rewritten for the restored layout). The paper, the report and the Phase 2 deck, guide, brief, explainer, survey update and diary are left for the final stage.

**Checks (final code).** Full suite (fast and slow) **386 passed, 2 skipped** on 13 Dec (12 min 22 s, 388 collected) on the final code; an earlier full run the same day (384 passed, 2 skipped) preceded the least-used-first scheduling, the page-freeze fix and their tests. API live check 23 of 23 (new: no bedroom, bathroom or kitchen -> 422; a small request answered 24 times gives only 200 or 409 and never repeats a layout; five hogging requests plus an ordinary one: the ordinary one answered in 6.7 s). Browser check 19 of 19 (new: a one-floor house with 3 living rooms; minimum 1 on bedrooms, bathrooms, kitchens).

**Still needed from the user at the final stage (unchanged from 13.36 and the paper placeholders):** paper submission details, designations and e-mails, base-paper page range, ResPlan authors and venue; any data from the user's side; then the paper, the report, and the Phase 2 deck, guide, brief, explainer, survey update and diary.


### 13.47 13 Dec 2026 (IST): session wrap-up: status, failed and reworked tasks, pending work, data needed from the user, topics discussed (no code changed in this entry)

Written at the user's request ("update the logs for this session; include remaining tasks, failed tasks, tasks that need reworks, current status, pending works, user required data and all other topics discussed"). It covers the whole session (12-13 Dec, which continued the 7-8 Dec work); the code work itself is in 13.39 to 13.46. Percentages are my judgement, not measurements.

**A. Topics discussed in this session, in order (user request -> where it is recorded)**
1. *Colour themes from the Sanzo Wada PDFs* (two light and three dark themes, dark default, several selectable) plus *ideas to improve the project within our abilities* -> 13.39, ideas list in 13.38.
2. *"Do 1-7 now"* (plan persistence, SVG/JSON export, nearest-supported-mix buttons, compare view, share codes, room areas, reproducibility table) -> 13.40.
3. *"Output must be faster; runtime must never exceed one minute; all generations unique and never repeated"* -> 13.41 (parallel worker pool, hard deadline, bounded grid search, layout record). Later: small requests have few visibly different layouts, so "never repeated" is kept as "never identical, and as different as possible".
4. *"What should we do next"* -> advice given: variety work first, then the corridor label, then the re-run, then commit. Outcome: label fixed, variety tried and not adopted, variable room sizes left as future work (13.42).
5. *Questions about the research paper* (answered in chat, nothing edited at the time):
   * *Will the app work affect the paper?* Yes: the application description, the 91 s first-request figure, the 258 tests and the "same seed, same layout" wording were out of date; the finding that small requests admit few different layouts is new material.
   * *What will the paper be about?* One thesis: N-WFC plus macro-zoning plus an independent validator gives reliable, reproducible, time-bounded plans; the 60 s limit, no-repeat record, share codes and exports are system engineering, not research claims.
   * *How is it different from the base paper (degree and percentage)?* Measured text overlap with Nie et al. (body text, tables, figures and algorithm blocks stripped): 4.1% of the paper's text in runs of 4 identical words, 2.8% at 6 words, 2.0% at 8 words (shared technical phrases, not copied prose); the contribution difference is a reading, not a measurement: the nested-WFC theory is inherited, the domain, the 1,968-tile floor-plan tile set, the two constraint layers, the macro planner for exact room counts, multi-floor generation with an aligned staircase, the independent validator and the evaluation are new; no single "% different" is defensible. **Caveat added today:** that answer said N-WFC was about twice as slow as baseline WFC; the 12-13 Dec benchmarks show 1.03x (edge matching only, large grids) and 0.82x with Layer 2, so that sentence is out of date (see D).
   * *What is unique?* Three quick web searches, not a systematic review. Nearest work found: PlanNet (TVCG 2023), Hierarchical WaveFunction Collapse (AIIDE), TileGPT (GECCO), an architectural WFC study, GFLAN and DStruct2Design (room counts as input, not WFC). Least covered in the paper: the macro planner above an unchanged N-WFC solver; multi-floor on one shared grid with an aligned staircase; the independent validator with a layer ablation. Wording advice: "to our knowledge, no prior work combines ...". **Those references came from a web search, are not in the project files and were not added anywhere; the user would have to read and verify them first (standing rule: no references that are not in the project files).** Hierarchical WFC is the one a reviewer will ask about.
6. *"Complete your recommendations"* and *"how much is completed"* -> about 90% overall at the time (software about 95%, performance about 90%, evaluation about 85%, documents about 85%); *"complete the working software, performance and research evaluation to 100%; future work referenced, not implemented"* -> 13.44 and `docs/FUTURE_WORK.md`.
7. *Phase 1 / Phase 2 split, "could the other limits be solved?", commit, completion status* -> 13.45. The limits question: outside-cache requests (quick option: require a bedroom, bathroom and kitchen; full option: prebuild and planner work), API overload fairness (cap per-request worker use), the one concurrent-browser miss (soak test). All three were closed or addressed in 13.46 (the quick option was taken under the instruction "all of the project except reports and paper must be over").
8. *"Leave the paper and report aside ... collect all Phase 2 data ... complete all benchmark tests ... leave pre-November documents unchanged"* -> 13.46.

**B. Current status (end of 13 Dec; judgement)**
| Area | Status |
|---|---|
| Working software | Complete against the supported scope: 1,143 requests supported, 99 refusal entries; full suite 386 passed, 2 skipped; API live check 23 of 23; browser check 19 of 19. |
| Performance | Complete: every supported request returned a rule-passing layout in two full passes (844 of 844 twice; 299 of 299 on the second pass of the living-room set); mean 8 to 9 s, slowest 48.4 s; the 60 s (app) and 55 s (API) limits never broke. |
| Research evaluation and data pack | Complete for the plan: `phase2/results/` (index `DATA_INDEX.md`), `phase2/screenshots/`. One machine, one author; trial counts 24 to 60 per configuration. |
| Phase 1 documents | Complete and frozen, verified unchanged against `d304b66` and `191ee5c`. |
| Phase 2 documents | `phase2/docs/` (README, ARCHITECTURE, BENCHMARKS, REPRODUCIBILITY) current. `phase2/paper/` (11 pages) and `phase2/report/` (56 pages) are drafts with the earlier 13 Dec numbers: **out of date** (see D). Deck, guide, brief, explainer, survey update, diary: not written. About 55 to 60% of the Phase 2 document set. |
| Overall | Everything except documents is finished; the user deferred the paper and report to the final stage. |
| Version control | Two commits this session (`191ee5c` Phase 1, `0484653` Phase 2). Everything after is **uncommitted** (about 49 modified tracked files, 10 staged renames or deletes from the restoration, 10 new paths including `phase2/results/`, `phase2/screenshots/`, `phase2/docs/` and five new experiment scripts). Commit only when the user says so; no attribution lines. |
| Processes | I stopped only the servers and runs I started (by pid). The user's own Streamlit (pid 97656) was not running at the end of the session; I did not stop it by any command (cause unknown, possibly closed by the user). About 55 older processes under the user's systemd session, including four spawn workers about 15 hours old, are the user's and were left alone. |

**C. Tasks that failed or went wrong this session, and what happened** (Fixed / Open)
| # | What failed | Resolution |
|---|---|---|
| 1 | Paper compile broke on an unescaped `_` in `\texttt{results/FULL_SPACE.md}` | Fixed (`FULL\_SPACE`). |
| 2 | `pkill -f borderline.py` also killed my own shell | Rule recorded: stop processes by pid or task id only; never `pkill -f` with a pattern that can match the shell. |
| 3 | `borderline.py` had no `__main__` guard (spawned workers re-ran it) | Fixed. |
| 4 | `test_a_refused_mix_offers_a_one_click_alternative` and a `test_suggest` kitchen test went stale after the refusal list grew | Fixed (the test follows the first "Try" button; (2,3,3,2,3) used). |
| 5 | Full suite: `test_a_new_layout_is_preferred_to_a_barely_different_one` failed (novelty measured against discarded candidates, timing dependent) | Fixed in `src/timed_generation.py`. |
| 6 | `git rm` removed two October result files from `results/` | Re-added; `results/prebuild_2026-10-21.log` and `scorer_ablation_2026-10-23.txt` are back. |
| 7 | One concurrent-browser miss earlier (38 of 39 concurrent generations passed) | **Open, probable cause found, not proven.** The app's "Auto-sized grid" caption ran a grid search on the page thread for any request whose grid was not cached (multi-floor totals were never cached); three browsers asking for a new 3-floor 6/6 request at once could block each other for tens of seconds. That call was removed (13.46). Nine further concurrent generations since all finished (13.3 to 33.2 s). |
| 8 | `chain2.sh`: the line `step code TAILN=3 ...` could not run | The code-metrics step was run separately. |
| 9 | API latency run: 7 of 15 sequential requests for a 2-bedroom house answered 503 | Fixed: most-different non-identical layout, else 409 (13.46). Result recorded: after about 13 to 23 answers a tiny request has run out of new layouts. |
| 10 | Live overload check: the ordinary request waited until the 55 s limit with pure round-robin; the old overload step used no-kitchen mixes that are now refused | Fixed: least-used-first scheduling (answered in 6.7 s); check rewritten. |
| 11 | `failure_breakdown.py` first run: 120 of 232 rows were `ValueError` (the refusal list rejects the very mixes it explains) | Fixed (list switched off in the script) and re-run: 232 rows with rule names. |
| 12 | Browser check: the page hung at "3 living rooms" (UI freeze, see 13.46); two check steps were flaky (image arrival race; wrong attribute for the minimum) | Defect fixed; check steps fixed; 19 of 19. |
| 13 | Screenshot script: wrong Playwright call; first pictures taken while sections were still loading | Fixed; all 13 files retaken after full render. |
| 14 | My own new scheduling test failed (other unserved requests tie at zero) | Test redesigned. |
| 15 | Whole-space sweeps: 42 requests (one-living-room set) and 7 (living-room set) failed twice or unreliably | Refused by design (99 entries); not a bug, a scope decision. Listed in `FULL_SPACE.md`. |
| 16 | The 80-request sample outside the cache: 38 passed, 16 broke a rule, 26 returned nothing | Closed by closing the scope (13.46); kept as history. |
| 17 | October data lost earlier: `results/exp_scorer_ablation.csv` (23 Oct) and the 27 Oct `data/generated/` | **Not recoverable.** Documented in `docs/PHASES.md`. |
| 18 | Earlier in the session the paper and report were edited in place (12-13 Dec), against the Phase 1 rule | Undone; Phase 2 copies in `phase2/`; one assumption remains (see D, item 6). |

**D. Tasks that need rework (for the final stage)**
1. `phase2/paper/paper.tex` and `phase2/report/`: replace 844 supported and 92 refused with **1,143 and 99**; add the closed scope (at least one bedroom, bathroom, kitchen; one-floor living rooms 1 to 4); drop the "outside the cache" paragraphs and the 80-request sample as a limit (keep as history); test count 368 -> **386 passed, 2 skipped**; API check 17 -> **23**, browser check 17 -> **19**; add the API 409 behaviour, least-used-first scheduling with preemption, the page-freeze fix.
2. New tables to bring in from `phase2/results/`: E1 to E5 on the current code (the report currently shows the older E1 to E5 output from `data/generated/`, which was overwritten on 7 Dec); API latency; memory and CPU use; failure breakdown by rule (`rooms_rectangular` 124, `corridor_share` 114, `bathrooms_flush` 75 of 232 failing first-attempt buildings); environment and code/test counts; the living-room sweep.
3. Paper positioning sentences written in the earlier answers (item A5) assumed "N-WFC about twice as slow". Re-check every such sentence against `phase2/docs/BENCHMARKS.md` (now 1.03x edge-only at 46x46, 0.82x with Layer 2, constant memory).
4. Appendix B screenshots: use `phase2/screenshots/` (manifest lists request, seed, share code); the old ones may show the removed plan-size slider. Dark theme is the app default; light themes are in the set.
5. Page-break and blank-space check of `phase2/report` (56 pages) and `phase2/paper` (11 pages) after the edits.
6. Assumption to confirm: the October paper's `paper/figs/wfc_vs_nwfc.png` was recovered from the report's October image (the original was overwritten on 12 Dec); believed the same image, unverified.
7. `phase2/results/environment_full.json` and `DATA_INDEX.md` record the working tree (commit `0484653`, dirty files): regenerate after the next commit (`collect_phase2.py environment` and `index`).
8. Minor, not fixed: `experiments/e1`-`e5` docstrings still say "90 tiles" (the set has 1,968); the app's Streamlit log prints a harmless "Arrow-incompatible dataframe column `satisfaction`" warning for the recent-generations table and matplotlib `findfont` warnings; `data/grid_cache.json` (git-ignored, local) holds 11 stray entries written by the old caption code (unused, harmless).
9. The repository-root `README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md` and `results/` are the October text on purpose; nothing there points to `phase2/`. Adding a pointer line would edit a Phase 1 file: the user decides.

**E. Remaining and pending work, in order**
1. Wait for the user's go-ahead and data for the final stage.
2. Commit the current work when the user says so (no attribution lines), then regenerate the two data-pack files in D7.
3. Paper and report: rework D1 to D6; compile both; page-break checks.
4. Phase 2 deck, presentation guide, video brief, explainer, survey update, diary (which of these are wanted is the user's choice; each takes numbers from `phase2/`).
5. Optional future work (not implemented, `docs/FUTURE_WORK.md` F1 to F18): variable room sizes, one thin corridor network across floors, a planner that accepts the refused mixes, 4 floors, more than one living room on multi-floor houses, windows and building-code rules, edit-and-regenerate, DXF export, a per-user layout record, browser checks in CI, a compiled solver, architect review, more machines and tile sets, a better scorer, the origin of the door look-ahead.

**F. Data and decisions required from the user** (nothing here can be settled from the code; "default" is what is done if told "use your judgement")
*Data for the paper and survey:* affiliation, e-mail and designation of each author (no default, not invented); author order and corresponding author (default: Alfred Joseph Baju first and corresponding, Ms. Linsa Mathew second as in the survey file; the paper also names L. Mathew and J. John, whose designations and e-mails are needed); target venue and page limit (default: keep the current length, IEEE format); the code-availability line; ResPlan authors and venue (arXiv 2508.14006: confirm the reference may be completed from the arXiv page); base-paper page range (892-902 or 892-904); the `[TO CONFIRM]` submission details. "Data from my end" (the user's words, 13 Dec): the user has not yet said what it is; ask at the start of the final stage.
*For the report, deck and guides:* which Phase 2 documents to write; which documents take the new title "Generalizing Nested Wave Function Collapse to Structurally-Constrained Architectural Floor-Plan Generation" (report and diary already do); whether the title page says Phase I or Phase II; for a Phase 2 deck: authors, the "paper drafted" line, the applications wording, the hardware line (Ryzen 7 7435HS); which theme the Appendix B screenshots use (default: dark, plus the five-theme set); whether python-pptx may be installed into `../venv315` (the deck build script is not in the project).
*Decisions:* when to commit (the user decides, do not ask again); whether to add a Phase 2 pointer to the Phase 1 README; whether any web-search reference (item A5) may be added after the user has read it; whether the scope decisions in 13.38 (D1 to D6: variable room sizes, 4 floors, looser grid, more living rooms, thin corridor network) stay future work (default: yes); whether to run a longer soak of the concurrent browser check; whether to ask the user to open the app once in their own browser (PDF layout cannot be judged from the terminal).

**G. Limits and risks to state in the final documents**
* Everything was measured on one 8-core-class machine (AMD Ryzen 7 7435HS, 16 logical CPUs, 16 GB); the 50 s engine budget leaves less room on a slower machine, and the slowest supported requests took 40 to 48 s here.
* The supported-set guarantee is measured (two full passes), not proved; the refusal list rests on one to three runs per request and is approximate.
* A tiny request runs out of visibly different layouts (a 2-bedroom house: about 13 to 23 answers); the API then answers 409, the app says nothing new could be found.
* The preemption rule answers 503 to the request whose task was stopped.
* The library still accepts a request with no bedroom, bathroom or kitchen (no guarantee); the app, API and share codes refuse it.
* The one-floor living-room grids are the one-living-room grids (the shared-grid key counts one living room per floor); the planner places up to four inside them.

**Not changed in this entry:** code, data, tests, results.
