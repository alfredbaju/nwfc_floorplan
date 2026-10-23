# HANDOFF — read this first in a new chat

Last updated: 21 Oct 2026, about 23:15 IST. This file replaces the earlier running notes; the old
history is in `PROJECT_LOGBOOK.md` and `CODE_CHANGE_LOG.md`. Everything here was checked on that date unless
marked "unverified".

## 1. Standing rules from the user (follow these)
1. **Commit only after every test and every run comes out perfect.** An open, unchecked concern blocks a
   commit; "tests pass" is not enough if a known problem is outstanding. (Saved in the user's memory as
   `commit-only-when-everything-passes`.)
2. **Never add Co-Authored-By or any AI/Claude attribution** to commits, PRs, the report, the diary or any
   document. All work is credited to the user, Alfred Joseph Baju. The report and diary must not mention AI
   assistance.
3. Documents for the user's college must follow the format files the user supplied (LaTeX template for the
   report; "Project Diary format.pdf" for the diary). Keep content to what the project, the base paper and the
   logbooks support; do not invent citations, dates or results. Ask when a detail is genuinely unknown.
4. Times in the logbooks are IST.

## 2. What the project is
Final-year project (Amal Jyothi College of Engineering, CSE, B.Tech 2023-27): a generator of schematic
multi-floor architectural floor plans using Nested Wave Function Collapse (Nie, Zheng, Zhuang, Togelius,
IEEE Trans. Games 16(4), Dec 2024; the paper PDF is in `docs/`). Own contributions: two-layer constraints,
a macro-level zoning planner with exact room counts, suites, shared-grid search, validator, API, app.
Output is a concept layout, **not** building-code compliant.

Student: Alfred Joseph Baju, Reg. AJC23CS036, Roll 35. Guide: Ms. Linsa Mathew (Assistant Professor).
Project coordinator: Dr. Jacob John. HOD: Dr. Juby Mathew.

## 3. Current state (verified 21 Oct 2026)
* Git: latest commit `876845c`. Working tree: `docs/HANDOFF.md`, `docs/PROJECT_LOGBOOK.md`,
  `docs/CHANGE_OVERVIEW.md`, `docs/CODE_CHANGE_LOG.md` modified or new, plus untracked `report/`,
  `docs/tools/`, `experiments/check_fallback_grids.py`, `results/prebuild_2026-10-21.log`,
  `results/fallback_check_2026-10-21.txt`. **Nothing is running in the background.**
* Tests: fast suite `../venv/bin/python -m pytest -m "not slow" -q` (about 3-4 min) gave 224 passed, 2 skipped,
  0 failed. The 33 slow tests were not run this session.
* Grid cache: `data/grid_cache_prebuilt.json` holds exactly the 936 supported requests at cache version
  `2026-10-21a` (`python experiments/prebuild_grids.py --check` prints "0 requests to build").
  `GRID_CACHE_VERSION` in `src/zoning.py` must be bumped, and the prebuild re-run (about 9 hours), after any
  change that affects grid choices or planning.
* The first-request slowness that started this thread (91 s to 300+ s for large requests) was the one-off grid
  search, not plan generation. Now: live search capped at 120 s, supported requests all cached, unsupported
  counts rejected up front (`multi_floor._check_supported`).

## 4. RESOLVED 23 Oct — fallback-grid failures (restricted range)
Full check of all 261 fallback requests (seed 1; `results/fallback_check_all_2026-10-23.txt`): 50 had hard-rule
violations (49 with 2 kitchens; 30 with 1-2 bedrooms; slowest 141 s). Decision (made by the assistant, user said "do
what you think is best"): refuse those 50 exact mixes via `data/unsupported_requests.json` (floors, bed, bath,
kitchen, balcony), checked by `multi_floor.unsupported_reason` in the generator, API (422) and app. Tests on 23 Oct:
fast 224 passed, 2 skipped; slow 34 passed. Only seed 1 was tried, so some refused mixes may work with other seeds.
Commit `876845c` was not reverted (its cache is still valid). Nothing committed yet. If the range is now final, update
the report: DONE 23 Oct (Chapter 4 now says 886 supported, 50 refused; still 29 pages, max 35% blank).
Original problem description follows.

### (original) OPEN PROBLEM
The prebuild ended on a fallback grid for 261 of 936 requests (248 "no grid met the corridor target", 13
"no grid gave clean plans"; `results/prebuild_2026-10-21.log`). A validation sample
(`experiments/check_fallback_grids.py`, output in `results/fallback_check_2026-10-21.txt`, seed 1, 14 requests)
found **5 requests with hard-rule violations**:

| Request | Hard violations | Time |
|---|---|---|
| 2 floors, 1 bed, 1 bath, 2 kitchens | 1 | 15 s |
| 3 floors, 2 bed, 1 bath, 2 kitchens | 1 | 27 s |
| 3 floors, 2 bed, 3 bath, 2 kitchens | 2 | 15 s |
| 3 floors, 2 bed, 4 bath, 2 kitchens, 3 balconies | 4 | **164 s** even with a cached grid |
| 3 floors, 7 bed, 2 bath, 2 kitchens, 3 balconies | 1 | 46 s |

The other 9 sampled requests passed every hard rule. Only one seed per request was tried, so the failure
rate is unknown. Pattern: few bedrooms with 2 kitchens, or dense bathroom/balcony mixes.

Options offered to the user (no answer yet): (a) restrict the supported range for those mixes (e.g. allow 2
kitchens only with enough bedrooms; rebuild or remove the affected cache entries), (b) improve the planner
for them, (c) accept and document as known limitations. The user also has not said whether to revert commit
`876845c` (it was made before this check, which broke rule 1; it contains only the cache and notes).
**Do not commit until this is resolved or the user explicitly accepts it.** A wider sample (all 261, several
seeds) would show the real failure rate:
`python3 experiments/check_fallback_grids.py results/prebuild_2026-10-21.log 261` (slow: roughly 15-30 s per
request, some 160 s).

## 4b. Done 23 Oct (after section 4)
* "Schematic concept only" notice: drawn on every rendered figure (`visualize.SCHEMATIC_NOTICE`, so PDFs and API PNGs
  carry it), shown as a banner in the app, and a `notice` field in the API response. Tested.
* Building time budget: retries now get `deadline=started+45 s` (each floor's search is capped at its share, min 5 s).
  A hard cap on the first attempt or on the planner's re-plan loop was tried and REJECTED: it made a supported request
  (3f, 3 bed, 6 bath, 2 kitchens, 2 balconies, seed 1) break 2 hard rules, so the first attempt can still exceed 45 s
  (about 40-57 s measured on the slowest supported mixes; the former 150 s cases are now refused). Full suite: 259 passed.

## 5. Other pending work (best order, after section 4)
0. **Before any commit, run the slow tests too** (`../venv/bin/python -m pytest -q`, about 3 minutes more than the fast suite per the README; 33 tests marked slow, not run on 21 Oct). Standing rule 1 needs every test to pass, and only the fast suite has been run so far.
1. Speed up the first-time grid search (unmeasured ideas): key the plan memo in `_grid_quality_floors` by
   (counts, forced stair, seed) instead of floor index; submit candidates one at a time instead of
   `pool.map` batches of 8; test a worker cap above 8 (machine has 16 cores); share ground-floor plans
   between requests in the prebuild. Keep chosen grids identical. Do not time things while a prebuild runs.
2. `generate_multi_floor_building` can overrun `BUILDING_TIME_BUDGET` (45 s): it is only checked between
   attempts. Pass the remaining time down as the per-floor budget.
3. `app.py`: `MAX_FRESH_TRIES = 5`, `FRESH_TRY_BUDGET = 20 s` only limit starting new tries.
4. Unbuilt requirements: one door per room, one thin corridor network across all floors, a "schematic
   concept only" notice in the app and outputs.
5. Research items: re-run E1-E5 on the current pipeline; learned-scorer on/off ablation (the scorer is on by
   default in the app and has never been evaluated); origin of the door look-ahead in the solver is unrecorded.
6. Keep the logs current: re-run `python3 docs/tools/make_code_change_log.py` after commits; the logbook and
   overview reference line numbers of `PROJECT_LOGBOOK.md`, so only append to it (or fix the overview).

## 6. Deliverables made for the college (all in `report/`, none committed)
* **Project report** (LaTeX, from the user's template): `Main.tex` + `title.tex`, `declaration.tex`,
  `certf.tex`, `ackn.tex`, `abstract.tex`, `abbrevations.tex`, `intro.tex` (all five chapters), `bibilo.tex`;
  figures in `figs/`, `wfc_vs_nwfc.png`, `ajcelogo2023.png`. Preview: `Main_preview.pdf` (29 pages). Build:
  `mkdir -p /tmp/rb && /home/linuxbrew/.linuxbrew/bin/tectonic -X compile Main.tex --outdir /tmp/rb`
  (tectonic was installed with Homebrew; no TeX Live on this machine).
  Requirement from the user: no page more than 40% blank. Check with
  `report/tools/measure_blank_space.py` (last result: max 35%). Edits to wording or figures can break this;
  re-measure after every edit. Equations (from the base paper) and 10 plan figures (1/2/3 floors) are in
  Chapters 2-4. The two- and three-floor plans come from the user's `floor_plan_seed*.pdf` files (in
  `~/Downloads`); the one-floor plan (seed 11) was generated by the project. Seeds 350089 and 68577 were
  deliberately left out (older versions with jagged or L-shaped rooms). Room counts were checked from the PDF
  labels; the plans were not re-validated.
* References: [1] Nie et al., [2] Gumin, [3] ResPlan (no author: the dataset README withholds it), [4]-[8] taken
  from the base paper's own reference list (Karth and Smith 2022, Merrell 2021, Bailly and Levieux 2023,
  Kim et al. 2020, Babin and Katchabaw 2021). References written from memory were removed on the user's
  instruction: **do not add references that are not in the project files.**
* Name, register number, guide and coordinator are filled in everywhere.
* **Project diary** (`23CSD415` Project Phase I, from "Project Diary format.pdf"): `Project_Diary.tex` and
  `Project_Diary.pdf` (3 pages). Weeks 6 and 12 use neutral wording because the logbook has no record for
  15-24 Aug and 24 Sep-5 Oct. Weeks 16-17 are written as planned (report due 26 Oct, final review 27-28 Oct).
  The user confirmed: proposal presentation 21 Jul; abstract and base paper submitted to the shared folder;
  commencement 13-07-2026. Signature and remarks columns are intentionally blank.
* The report says grid choices were precomputed for all 936 supported requests. If the user restricts or
  changes the supported range (section 4), update Chapter 4 "Generation Time for Large Requests", the
  conclusion and the abstract's timing statement, then re-measure blank space.

## 7. How to work here
* Python: use `../venv/bin/python` from the project root (the venv is
  `/var/home/alfredbaju/Desktop/Code/MainProject/venv`). Requirements were installed from
  `requirements-dev.txt` and `requirements-api.txt`.
* Run the app: `streamlit run app.py`; API: `uvicorn api:app --app-dir src --port 8000`.
* Time one request: call `generate_multi_floor_building(ts, num_floors=N, room_counts=req, seed=S)` with
  `logging.INFO` to see grid choice and attempts. To force a cold grid search set `NWFC_NO_PREBUILT=1` and use
  a request not in `data/grid_cache.json`.
* Do not edit `src/zoning.py` while a prebuild is running (child processes re-import it).
* The sandbox has been reset before and lost uncommitted work. Because commits are gated by rule 1, tell the
  user when important uncommitted work exists instead of silently committing it.

## 8. Document map
* `docs/PROJECT_LOGBOOK.md` — dated history (IST), phases, algorithms, problems, completion estimate, and
  section 12 with the 21 Oct evening session. `docs/CODE_CHANGE_LOG.md` — per-commit changes (generated).
  `docs/CHANGE_OVERVIEW.md` — summary with line references into the logbook.
* `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md`, `README.md` — how the system works and the measured results.
* `PROJECT_HANDOVER.md` (root) — an older handover (17 Oct); where it disagrees with this file, trust this file.
