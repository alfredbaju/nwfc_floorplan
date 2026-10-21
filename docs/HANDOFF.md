# Handoff: slow generation for large room counts

Last updated 2026-10-21. Written so a fresh session can pick up without the earlier chat.
Nothing below is committed yet (git has 12+ modified files on top of commit 5c4a8df).

## Problem
Requests with many rooms (roughly 5+ bedrooms and 5+ bathrooms, 2-3 floors) sometimes take
90-300+ s to generate in the app, while similar smaller requests take under 10 s.

## Finding (measured 2026-10-21)
* The generator itself is fast: request {BED 5, BATH 5, KIT 1, LIV 1, BALC 2}, 2 floors, with a
  second entrance near the kitchen, takes 4.5-11 s for 10 different seeds (including seed 498637,
  the one from the 91 s PDF `floor_plan_seed498637.pdf`). Each of those ran a single building
  attempt at strict level 1.
* The slow part is `zoning.choose_shared_grid` (the grid search) the FIRST time a request is
  seen. Result is cached by `_grid_cache_key` in `data/grid_cache.json` (runtime) and
  `data/grid_cache_prebuilt.json` (shipped). The prebuild log shows the largest requests
  take 86-315 s each to search. The 91 s plan was almost certainly this one-off search; once
  cached the same request takes about 5-10 s.
* So the fix is: (a) cover every supported request in the prebuilt cache, (b) bound the live search,
  (c) optionally make the search itself faster.

## Done so far
1. Uncommitted work from earlier sessions (not mine to re-derive): room-share rules
   (`LIVING_MIN_SHARE`), floor load levelling (`_level_crowded_floors`), strict effort levels
   (`_STRICT_EFFORT`), `BUILDING_ATTEMPTS`/`BUILDING_TIME_BUDGET`, widened grid window,
   limits of 8 bed / 8 bath / 2 kitchen / 3 balcony and max 2 bathrooms per bedroom in app and API,
   `GRID_CACHE_VERSION = "2026-10-21a"`.
2. This session:
   * Installed `requirements-dev.txt` + `requirements-api.txt` into `../venv` (it was empty).
     Run tests with `../venv/bin/python -m pytest -m "not slow" -q` (about 4 min).
   * Fast suite: 223 passed, 2 skipped, 1 failed. The only failure is
     `tests/test_grid_search.py::test_prebuilt_grids_cover_common_requests`, because the
     prebuilt cache is incomplete. The four failures recorded in `.pytest_cache` earlier no longer fail.
   * `src/zoning.py`: `GRID_SEARCH_TIME_BUDGET` 600 -> 120 s and the break is now unconditional
     (before: only once a feasible grid existed, so it could run on); the widened second window is
     skipped once time is up. Fallback when no grid is feasible already existed (`A0+3, B0+3`).
   * `experiments/prebuild_grids.py` passes `time_budget=3600.0` so cached choices are not cut short.
   * Started `experiments/prebuild_grids.py` in the background (517 requests were missing out of 936;
     344 more entries in the file are for the old version `2026-10-19o` and are ignored).
     At 859 s it had finished 7; the largest take about 2 min each; smaller ones are faster.
     It writes to `data/grid_cache_prebuilt.json` as it goes and is resumable (re-run the same
     command; `--check` lists what is missing). It was started with the OLD 600 s budget code.

3. Later in the same session (fast suite re-run: same single failure, the coverage test):
   * `multi_floor._check_supported` (called at the top of `generate_multi_floor_building`) raises
     ValueError for more than 8 bed / 8 bath / 2 kitchens / 3 balconies, floors outside 1-3, or more than
     2 bathrooms per bedroom (`MAX_ROOM_COUNTS`). Covered by `TestSupportedRange` in tests/test_new_features.py.
   * The grid-search time budget is now forwarded to `grid_search_cli.py` (job key `time_budget`),
     so item 6 below is done.

## Open issues / plan (best order)
1. Let the prebuild finish (hours). Re-run `python experiments/prebuild_grids.py --check` until it
   reports nothing missing, then run the full fast suite; the coverage test should pass.
   Do not time anything while it runs: it uses the cores and skews results.
2. Drop the stale `2026-10-19o` entries from `data/grid_cache_prebuilt.json` once the new set is complete.
3. Speed up the grid search itself (not started): profile `_evaluate_grid_candidate` for a large
   request such as 2 floors / 5 bed / 5 bath; candidates are tested over every floor with 120
   candidates each. Ideas: test distinct floor-count signatures once (floors with identical counts
   repeat work), lower candidate count for the screening pass, start near the previous size.
4. `generate_multi_floor_building` can overrun `BUILDING_TIME_BUDGET` (45 s) because it is only
   checked between attempts; a strict-level-3 attempt on a dense floor can be long. Consider passing
   the remaining time down as the per-floor budget.
5. DONE (with test).
6. DONE.
7. App retries: `MAX_FRESH_TRIES = 5`, `FRESH_TRY_BUDGET = 20 s` in `app.py` only limit starting new
   tries; a single try is not interrupted.
8. Commit when the user asks. Project memory rule: never add Co-Authored-By / AI attribution lines
   to commits or PRs.

## Useful scripts (in the session scratchpad, may be gone; they are short)
* Timing one request: build `req`, call `generate_multi_floor_building(ts, num_floors=2, room_counts=req, seed=...)`
  with `logging.INFO` to see per-floor grid choice and attempts.
* To force a cold grid search for timing, set `NWFC_NO_PREBUILT=1` and use a request not in `data/grid_cache.json`
  (or delete its key).

## Grid search code review (read-only, 2026-10-21, nothing changed yet)
Cost model: per candidate grid, `_evaluate_grid_candidate` -> `_grid_quality_floors` plans every floor
`tries` times (2 as a screen, then 4) with `plan_subgrid_assignment_best(n_candidates=40)`. Candidates go to
8 fork workers in batches, ascending area, first grid with typical corridor share <= accept wins.
Ideas, all unmeasured (profile first, after the prebuild; keep chosen grids identical):
1. `memo` in `_grid_quality_floors` is keyed by floor INDEX. Key it by (frozen counts, forced stair, seed) so
   upper floors with identical counts are planned once. Results must not change.
2. `pool.map` waits for the whole batch of 8; submit per candidate and consume in area order.
3. `n_workers` is capped at 8 (machine has 16 cores); test a higher cap.
4. Ground-floor plans (no forced stair) are recomputed for every request that shares them; a persistent
   memo would mostly help `prebuild_grids.py`.
Do NOT edit `src/zoning.py` while the prebuild is running if it spawns child processes (they re-import the file);
workers forked by the prebuild already hold the old code.

## Update 2026-10-21 (evening): prebuild finished
* `prebuild_grids.py --check` reports 0 to build; `data/grid_cache_prebuilt.json` holds exactly the 936 current-version (`2026-10-21a`) entries (stale `2026-10-19o` removed).
* Fast suite: 224 passed, 2 skipped, 0 failed (the coverage test now passes).
* The prebuild log shows 248 requests that ended on a fallback grid ("no grid met the corridor target") and 13 with "no grid gave clean plans". Open question: whether buildings for those requests still pass every hard rule. Worth a sample check before relying on them.
* Next per the plan above: profile and speed up the grid search (items 1-4), bound building attempts, then the unbuilt rules.
