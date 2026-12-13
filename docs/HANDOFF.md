# HANDOFF — read this first in a new chat

Last updated: 13 Dec 2026, IST, end of session (status, failed and reworked tasks, pending work, user-required data: 3m; scope closed, data pack, Phase 1 restored: 3l; Phase 1/2 split 1b); 12 Dec 2026 (60 s limit and no repeats 3i; ideas 1-7 built 3h; app colour themes 3g); 8 Dec 2026, end of session (generator improvements 3e, work left / ideas / decisions 3f; N-WFC fix 3c; sections 3-5 refreshed 24-27 Oct; 6-8 partly from 21 Oct). This file replaces the earlier running notes; the old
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
5. **Update the four log files as work happens**, per change, when it is completed or underway, not in one batch:
   append a dated entry to `PROJECT_LOGBOOK.md` (append only: the overview cites its line numbers), refresh this
   file, add a CUSTOM entry in `docs/tools/make_code_change_log.py` and re-run it, and fix `CHANGE_OVERVIEW.md`.
   (Saved in the user's memory as `update-logs-as-you-go`.)

## 1b. Phase 1 and Phase 2 (decision of 13 Dec 2026; full text `docs/PHASES.md`)
* **Phase 1 (frozen, never edit):** everything dated before November, exactly as in the commits `d304b66` and `191ee5c`: `report/` (54 pages, diary included), `paper/` (10 pages), `survey/`, the deck (`docs/NWFC_Project_Presentation.pptx/.pdf`), `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/`, and, restored on 13 Dec, `README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md` and `results/` (October numbers: 886 supported, N-WFC about 2x slower, 258 tests). Do not "correct" them.
* **Phase 2 (everything since November) lives under `phase2/`:** `phase2/docs/` (README, ARCHITECTURE, BENCHMARKS, REPRODUCIBILITY for the current code), `phase2/results/` (the data pack; start at `DATA_INDEX.md`), `phase2/screenshots/` (with a manifest), `phase2/paper/` (11 pages) and `phase2/report/` (56 pages, no diary), plus `docs/FUTURE_WORK.md` and `docs/PHASES.md`. The experiment scripts write to `phase2/results/`.
* **The only exceptions** (files outside `phase2/` that may change as work happens): the four logs, `docs/HANDOFF.md`, `docs/PROJECT_LOGBOOK.md`, `docs/CHANGE_OVERVIEW.md`, `docs/tools/make_code_change_log.py` with its generated `docs/CODE_CHANGE_LOG.md`, and the source code, tests and experiment scripts.
* **Left for the final stage (the user said so on 13 Dec; they need the user's data):** the paper and the report (drafts exist under `phase2/`), the Phase 2 deck, presentation guide, video brief, explainer, survey update and diary.

## 2. What the project is
Final-year project (Amal Jyothi College of Engineering, CSE, B.Tech 2023-27): a generator of schematic
multi-floor architectural floor plans using Nested Wave Function Collapse (Nie, Zheng, Zhuang, Togelius,
IEEE Trans. Games 16(4), Dec 2024; the paper PDF is in `docs/`). Own contributions: two-layer constraints,
a macro-level zoning planner with exact room counts, suites, shared-grid search, validator, API, app.
Output is a concept layout, **not** building-code compliant.

Student: Alfred Joseph Baju, Reg. AJC23CS036, Roll 35. Guide: Ms. Linsa Mathew (Assistant Professor).
Project coordinator: Dr. Jacob John. HOD: Dr. Juby Mathew.

## 3. Current state (27 Oct 2026; section 3b lists what changed on 25-26 Oct)
* Git: latest commit `d304b66` (23 Oct 22:41); before it `7ce1ff9` (refuse 50 mixes) and `876845c` (cache).
  Uncommitted: the four log files, `docs/tools/`, `report/`, `paper/`, `experiments/scorer_ablation.py`,
  `results/exp_scorer_ablation.csv`, `results/scorer_ablation_2026-10-23.txt`, `results/prebuild_2026-10-21.log`, and
  re-run E1-E5 outputs in `data/generated/`. **Nothing is running in the background.**
* Tests: full suite 368 passed, 2 skipped, 0 failed (13 Dec, 10 min 47 s, final code; section 3k).
  Fast subset: `../venv315/bin/python -m pytest -m "not slow" -q`; slow: `-m slow`.
* Grid cache: `data/grid_cache_prebuilt.json` holds all 936 requests at version `2026-10-21a`; **844 are supported** (13 Dec),
  92 mixes are refused (`data/unsupported_requests.json`: 50 from 23 Oct, 42 from the 13 Dec sweep). `GRID_CACHE_VERSION` in `src/zoning.py` must be bumped, and
  the prebuild re-run (about 9 hours), after any change that affects grid choices or planning.
* First-request slowness was the one-off grid search; now capped at 120 s, supported requests all cached, unsupported
  ones rejected up front (`multi_floor._check_supported`, `unsupported_reason`).
* Deliverables: report (54 pages, due 26 Oct, final review 27-28 Oct), diary, paper draft (10 pages), final-review deck, explainer PDF (section 3b).

## 3b. Changes since 24 Oct (25-26 Oct; all uncommitted; detail in logbook 13.21-13.34)
* **Random mode** now uses the macro planner (25 Oct, logbook 13.23).
* **Title** of the project is now "Generalizing Nested Wave Function Collapse to Structurally-Constrained Architectural Floor-Plan Generation" in the report (title page, certificate, declaration) and the project diary; the certificate page was tightened to stay on one page with signing space (13.26). Paper, survey, guide and older logbook entries still carry the earlier title; ask the user before changing them.
* **N-WFC slowdown, found but NOT fixed (13.27).** N-WFC measured about 2x slower than WFC because `_weighted_shuffle` in `src/nwfc.py` orders every candidate tile up front (quadratic weight calls). A scratch test with a lazy draw made N-WFC 8-15% faster than WFC (46x46: WFC 3.51 s, N-WFC 5.20 s, lazy 2.99 s); 30 seeds edge-consistent, room shares within about half a point, same-seed grids change. The user said to change nothing yet. Steps and the files that quote "2x slower" are in logbook 13.27.
* **App fixes in `app.py` (13.29, 13.30):** downloads no longer wipe the plans (`on_click="ignore"`, `requirements.txt` streamlit>=1.43); history for multi-floor and Random runs; "Independent rule check" box; refused mixes shown in the sidebar and Generate disabled; rough time estimate; a failed Random-seed run tries another seed; `src/multi_floor.py` failure message states the real attempt count and time budget. Verified through Streamlit AppTest (maximum requests: 1 floor 8/8/2 kitchens, 2 floors 8/8/1/3 balconies, 3 floors 8/8/2/3 all generate and pass every hard rule); 50 tests in test_new_features, test_service, test_api, test_suites pass; the full and slow suites were not re-run. The "Failed to generate floor 1 after 30 attempts" error (3 floors, 8 bed/8 bath/1 kit/2 balc) could not be reproduced in about 300 runs; if it recurs, ask for the seed.
* **Final-review deck** (`docs/NWFC_Project_Presentation.pptx`, `.pdf`, 20 slides) restructured to the required outline: Introduction, Problem definition, Literature survey, Proposed system (5-12), Results (13-14), Hardware and software, Applications, Advantages, Conclusion, References, Publication details (13.32). Hardware (Ryzen 7 7435HS, 16 threads, 15 GB) is from `lscpu`/`free`; confirm with the user the authors and the "full paper drafted" line on slide 20 and the applications wording. The build script is not in the project (python-pptx is not installed in `venv`); the previous deck is only in the session scratchpad.
* **Explainer PDF** `docs/NWFC_Presentation_Explained.pdf` (43 pages, source in `docs/explainer/part1-4.tex`, slide PNGs in `docs/explainer/slides/`) explains every slide in detail (13.31, 13.33); `docs/GEMINI_VIDEO_BRIEF.md` is a ready-to-paste prompt for a 6-minute explainer video (14 scenes). Re-export the deck PDF and rebuild the explainer whenever the deck changes.
* `docs/PRESENTATION_GUIDE.md` has only a note with the new slide order and a mapping from its old sections; its per-slide sections are the previous order and are partly stale.

## 3c. 7-8 Dec 2026: N-WFC fix applied, checks re-run (all uncommitted; detail in logbook 13.35)
* **Environment:** system Python is now 3.15.2 and the old `venv` is broken. Use `../venv315/bin/python` (e.g. `../venv315/bin/python -m pytest -q`). Section 7's `../venv` path is out of date.
* **N-WFC slowdown FIXED:** `_weighted_shuffle` in `src/nwfc.py` is a lazy generator (three new tests in `tests/test_nwfc.py`; `test_contradictions.py` seed re-pinned 28 -> 61). Measured: Layer 2 off, N-WFC 1.40x slower at 7x7, parity at 46x46; Layer 2 on, faster from 10x10 up, about 14% at 46x46 (9.1 s against 10.6 s). The 26 Oct "8-15% faster" scratch figure holds only with Layer 2 on. E1-E5, benchmarks and `results/TABLES.md` regenerated.
* **Checks:** full suite 262 passed, 2 skipped; `prebuild_grids.py --check` 0 to build (cache `2026-10-21a` still valid); all 211 supported mixes pass; 49 of 50 refused mixes still fail, one (2 floors, 1/3/3/2/3) passes with seed 1 only, list unchanged. Scorer on/off: identical layouts in 80 of 80 pairs, scorer now adds only 5-15% time (the old 1.5-2.3x is stale). App and API smoke-tested (not a real browser, not the PDF content).
* **Survey:** `survey/survey_ijera_reworded.tex`/`.pdf` (6 pages) is the highlighted-passages-reworded copy of `survey_ijera.tex`, highlights removed.
* **Documents still carry the old results** (2x slower, scorer 1.5-2.3x, old B/C/D/E tables): list in logbook 13.35, "Left to do" item 1. Update them together, then re-measure the report's blank space.

## 3d. Inputs needed from the user (full list with defaults: logbook 13.36; the CURRENT list is in 3m below and logbook 13.47 F; ask these first next session)
* Paper and survey: affiliations, e-mails, designations; author order and corresponding author; target venue and page limit; code-availability line; ResPlan authors (arXiv 2508.14006); base-paper pages (892-902 or 892-904).
* Report and deck: new Appendix B screenshots from a real browser; which documents take the new title; confirm authors, "paper drafted" line, applications wording and hardware line on the deck; whether the title page says Phase I.
* Scope: one door per room, single thin corridor network (default: future work); re-test the one refused mix with more seeds (default: leave 886/50); grid-search speed-up (default: skip).
* Housekeeping: when to commit; keep a one-sentence "before the fix" note on the old 2x result (default yes); open the app once in a real browser.

## 3e. 8 Dec 2026 (later): generator improvements, quality group (uncommitted; detail in logbook 13.37)
* Done: best-of-N in the app (slider, ranked table); one doorway per room (`src/door_trim.py`, last step of the pipeline; the soft rule `one_door_per_room` redefined); upper-floor corridors prefer to lie over the floor below's (overlap 0.26-0.33 -> 0.30-0.44). Full suite 269 passed, 2 skipped; cache check 0 to build.
* Known weak point: 3 floors / 6 bed / 3 bath / 2 kit / 2 balc with seed 1 fails one hard rule (kitchen not a rectangle) in all 4 building attempts; other seeds pass. A fragile mix, slightly worse with the corridor preference.
* Closed: the 50 refused mixes are structurally over-constrained (17 of 17 sampled fail on several rules); keep refusing them. Large 1-floor diversity is limited by the 11x13 grid.
* Decisions needed: variable room sizes (size profile through grid search, cache, planner, validator; about 9 h prebuild per profile); 4 floors (works in scratch, needs a several-hour prebuild); multiple living rooms, ground-floor balconies, non-rectangular footprints (not started).
* Before the documents are updated: re-run E1-E5 and the benchmarks (quality scores changed), regenerate `results/TABLES.md`.

## 3f. End of 8 Dec session: work left, ideas, decisions (full text: logbook 13.38)
* **Code state:** quality group done and tested (3e); nothing committed; nothing running in the background.
* **Work left, in order:** (1) decisions D1-D6 below; (2) any cache-changing work done together (variable room sizes, 4 floors, looser grid), one `GRID_CACHE_VERSION` bump and one ~9 h prebuild; (3) cheap engineering: reproducibility seed table, grid-search speed-up (only matters for new request types); (4) last: re-run E1-E5 and the benchmarks with more trials, regenerate `results/TABLES.md`, update `docs/BENCHMARKS.md`; (5) update every document (list in section 5 item 1b), re-measure report blank space; (6) close the user inputs in 3d; (7) commit when the user says so.
* **Decisions for the user (defaults if "use your judgement"):**
  * D1 variable room sizes (about 9 h prebuild per profile). Recommendation: only a limited version (e.g. a larger master bedroom), else future work. Default: future work.
  * D2 4 floors (works in scratch, 106 s; needs limits lifted in `multi_floor.py`, app, API, a several-hour prebuild, tests). Default: not now.
  * D3 looser grid for large 1-floor variety (cache change). Default: not now.
  * D4 multiple living rooms, ground-floor balconies, non-rectangular footprints, pinned rooms (planner redesigns). Default: future work, described in the report.
  * D5 if D1-D3 are accepted, batch them into one prebuild.
  * D6 accept "corridors line up" (alignment, not one thin network) and document the 3f/6/3/2/2 seed-1 weak point as a limit. Default: yes.
  * D7 the 3d inputs (paper placeholders, titles, deck confirmations, screenshots, when to commit) are still open.
* **Ideas not requested yet (usability):** export (DXF/SVG/JSON), lock a room or floor and regenerate, nearest-supported-mix hint for refusals, side-by-side compare of best-of-N plans, per-floor progress; research: ResPlan macro-plan ranking.
* **Unresolved report:** the Generate button looked greyed in two user screenshots; not reproduced (sidebar disables it for the 50 refused mixes and says why). Ask for the exact values if it recurs.

## 3g. 12 Dec 2026: colour themes for the app (uncommitted; detail in logbook 13.39)
* **Done:** five themes from Sanzo Wada's colour dictionary (dark: Midnight Indigo (default), Deep Forest, Plum Ember; light: Ivory Sage, Seashell Rose), picked in a sidebar "Theme" selectbox (a fragment when written; since 12 Dec evening it is not, see 3h; a plan on screen stays). New `src/themes.py`, `.streamlit/config.toml`, `tests/test_themes.py` (24 tests); `app.py` uses `show_table` (themed `st.table`) instead of `st.dataframe`/`st.json`; `render_floor_plan(..., palette=None)` draws themed, size-scaled figures (no palette = old output, so the report/API/experiments are unchanged). Fast suite 256 passed, 2 skipped; the slow best-of-N AppTest passes (it now reads `at.table[0]`); the full suite was not re-run. Checked in headless Chromium (Playwright lives in the session scratchpad, not in the project).
* **Limits:** the CSS targets Streamlit 1.68 markup (`data-testid`s); a Streamlit upgrade may need `theme_css` revisited. A plan keeps its colours until the next Generate. The deck, report figures and Appendix B screenshots still show the old light look; retake them in the chosen theme if wanted.
* **Open choice for the user:** which theme to use for report/deck screenshots (the default is dark; the figure colours in the report are the old light ones).

## 3h. 12 Dec 2026 (later): ideas 1-7 built (uncommitted; detail in logbook 13.40)
* **Done:** (1) the app keeps its result in `st.session_state["result"]` and redraws it on any widget change (theme picker is no longer a fragment; widgets are keyed); (2) SVG per floor and JSON per building downloads (`src/exports.py`); (3) refused mixes get one-click nearest supported mixes (`src/suggest.py`, also the single definition of "refused" for the app); (4) side-by-side compare view for best-of-N with "Show this one"; (5) share codes `NWFC1-...` and `?code=` links (`src/sharecode.py`); (6) room areas on the plan (metres per tile, default 0.30); (7) `experiments/reproducibility_table.py` -> `results/reproducibility_table.csv`, `docs/REPRODUCIBILITY.md` (all ten report/paper building figures regenerate and pass every hard rule).
* **Finding to know about:** regenerating seed 498637 gives the report figure's ground floor as a left-right mirror image, so the figure files (drawn by earlier app versions) are examples, not bit-exact reproductions. Same request and seed give the same building on the same code (tested). The report and paper were not changed; if the user wants bit-exact figures, redraw them from the current code.
* **Limits:** a code assumes default options (the app warns otherwise) and only reproduces on the current code and tile set; the one-floor app route differs from the library route used by the table; no DXF export.
* **Not started (agreed):** ideas 8-10: limited variable room sizes, re-run E1-E5 and the benchmarks and update the documents, the corridor-label fix (the label can land over the living room).
* **Checks:** Full suite (fast and slow) 339 passed, 2 skipped on 12 Dec (the run began before one assertion in `tests/test_suggest.py` was tightened to all 50 refused mixes; that file was re-run and passes); headless Chromium check of generate, theme change, compare, downloads, share code, link reload.

## 3i. 12 Dec 2026 (later): generation within 60 s and no repeated layouts (uncommitted; detail in logbook 13.41)
* **Done:** `src/timed_generation.py` (parallel worker pool, hard deadline, bounded grid search, `LayoutStore`), `src/single_floor.py` (the app's one-floor pipeline moved out), `app.py` uses them (deadline 30 to 50 s from the click, rest for drawing; downloads built on click), API deadline `NWFC_API_TIME_LIMIT_SECONDS` (55 s, 503 if nothing finished). Layout record: `~/.cache/nwfc-floorplan/layout_history.jsonl` (override `NWFC_HISTORY_FILE`; tests use a temp file via `tests/conftest.py`).
* **Rules now:** a random-seed layout is never identical (mirrors included) to one shown before for the same request; at least 10% different is preferred, otherwise the most different after 12 s; if all attempts repeat, nothing is shown. A typed seed or share code is reproduced as asked.
* **Finding:** small requests admit few visibly different layouts (1f 3/3/1: 4 at 10%, 34 at all, in 60 seeds), so heavy repeated use of one small request ends in low-novelty or no new layouts. Fix would be generator variety (idea 8), not a different check. Say so if the user asks for "unique forever".
* **Limits:** the API cannot kill a running worker; drawing very large pages can take up to about 10 s (budgeted); `NWFC_TIME_LIMIT_SECONDS` is a test hook.
* **Checks:** Full suite (fast and slow) 359 passed, 2 skipped on 12 Dec; headless Chromium timing runs listed in 13.41.


## 3j. 12 Dec 2026 (later): corridor label fixed; variety measured and not adopted (uncommitted; detail in logbook 13.42)
* **Done:** `src/visualize.py` `_label_cell` puts each room's label on the thickest cell of that room (a bent corridor was labelled over the living room; 8 of 78 rooms before); two tests in `tests/test_exports.py`. Layouts unchanged.
* **Tried and rejected:** longer macro-plan shortlist / more candidates in live generation adds no variety (1f 3/3/1: 5 layouts at 10% in every setting) and costs time; knobs removed. Real variety needs variable room sizes: every seed would change (share codes, reproducibility table, figures, experiments), and the sizes sit on the share rules. Decision for the user: do it later as its own step with a new share-code version.
* **Benchmarks and documents (logbook 13.43):** B, C, E, versions and the scorer on/off were re-run on 12 Dec (all seven pipeline requests pass every hard rule, 1.1 to 10.5 s; N-WFC time ratio 1.42 at 7x7 falling to 1.00 at 46x46 with edge matching only, 0.86 to 0.95 with Layer 2 on from 10x10; scorer adds 4% to 22%). (Note, 13 Dec: the paper and report edits mentioned here now live in `phase2/paper/` and `phase2/report/`; `paper/` and `report/` were restored to October, see section 1b.) `docs/BENCHMARKS.md`, README, `paper/paper.tex` (11 pages) and `report/intro.tex`, `report/abstract.tex` (55 pages) now quote them. STILL carrying the Oct numbers (2x slower, 80%, 0.6 to 6 s, 258 tests): the deck (pptx/pdf), `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/`, the survey copies, `report/Project_Diary.tex`; report Room Shares not re-measured.
## 3k. 13 Dec 2026: working software, performance and research evaluation completed against the supported scope (detail in logbook 13.44; Phase 1/2 split in 13.45)
* **Supported scope (13 Dec morning; final scope in 3l):** 844 supported requests (of 936 with a grid choice) and 92 refused mixes (`data/unsupported_requests.json`: 50 from 23 Oct, 42 from the whole-space sweep). Two full passes through the app's path (`experiments/full_space_sweep.py second`, `phase2/results/full_space_app_second_pass.csv`) returned a rule-passing layout for all 844 each time (mean 8.2 s, slowest 43.5 s). (The "outside the cache only the time limit holds" zone of that morning was closed in 3l.)
* **Added:** `src/killable_pool.py` (API pool that kills a task past its deadline and serves requests round-robin), `experiments/api_live_check.py` and `experiments/e2e_browser_check.py` (17 checks each; the browser one needs Playwright, which is not a project dependency), `experiments/full_space_sweep.py` (modes first, app, recheck, second, extended, refuse, summary), `experiments/room_shares.py`, `docs/FUTURE_WORK.md` (referenced, not implemented), `benchmarks.py --scale N`, `phase2/results/FULL_SPACE.md`.
* **Fixed:** API starvation under overload (killable pool); the reported novelty of a layout counted candidates that were never shown (`src/timed_generation.py`); the refusal message no longer says "try one kitchen".
* **Evidence re-run on 12-13 Dec with larger trial counts:** A 40, B 30, C 60, D 24, E 60 seeds, versions 30, scorer 60 seeds x 4 requests, room shares 60 seeds. Tables in `phase2/results/TABLES.md`, `phase2/docs/BENCHMARKS.md`.
* **Checks:** full suite 368 passed, 2 skipped (13 Dec, final code); API live check 17 of 17; browser check 17 of 17 (one earlier concurrent-browser miss, 38 of 39 concurrent generations overall); `prebuild_grids.py --check` not needed (no change that affects grid choices).
* **Still to do (final stage, with the user's data):** the paper and the report (`phase2/paper`, `phase2/report`; page-break checks), and Phase 2 versions (under `phase2/`) of the deck, guide, brief, explainer, survey update and diary (the Phase 1 ones keep the October numbers on purpose); paper placeholders that need the user. The screenshots exist (3l).

## 3l. 13 Dec 2026 (later): everything except the paper and the reports completed; Phase 1 restored; Phase 2 data pack (detail in logbook 13.46)
* **Request (user):** leave the paper and report for the final stage; complete everything else; collect all Phase 2 data and run every benchmark; leave every pre-November document unchanged and undo any change to one (the logs and this file excepted).
* **Restored to October (`d304b66`):** `README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md`, `results/`; December versions are in `phase2/docs/` and `phase2/results/`. `report/` and `paper/` were already restored (3k/13.45). Verified: `git diff` against `d304b66` and `191ee5c` lists no change to any Phase 1 document. Not recoverable: the 23 Oct `results/exp_scorer_ablation.csv` and the 27 Oct `data/generated/` (overwritten 7 Dec).
* **Scope closed:** at least one bedroom, bathroom and kitchen (app minimum 1, API 422, share codes); one living room per floor, a one-floor house may have 1 to 4. **1,143 supported requests** (844 + 299 one-floor living-room requests), **99 refusal entries** (92 five-field + 7 six-field living-room mixes). Two passes each: 844 of 844 twice; 299 of 299 on the second pass (the first pass failed 7, refused).
* **Software changes:** `KillableExecutor` serves the least-used request first and preempts a hogging task (an ordinary request during an overload answered in 6.7 s); API 409 when a small request has run out of new layouts (`generate_candidates(relax, stats)`), never a repeat; the app's "Auto-sized grid" caption reads the cached grid instead of running a grid search on the page thread (the page froze for 9 s to minutes with 2 or more living rooms).
* **Data pack (`phase2/results/DATA_INDEX.md` lists everything):** benchmarks A to E, versions, scorer, room shares, whole-space sweeps, failure breakdown, E1 to E5, API latency, resource use, environment, code and test counts, reproducibility table; `phase2/screenshots/` (13 files and a manifest).
* **Checks:** full suite 386 passed, 2 skipped (13 Dec, final code); API live check 23 of 23; browser check 19 of 19; `prebuild_grids.py --check` 0 to build.
* **Next:** wait for the user's data and the go-ahead for the final stage: paper, report, Phase 2 deck, guide, brief, explainer, survey update, diary. Commit only when the user says so; no attribution lines.

## 3m. End of 13 Dec 2026: status, what failed, what needs rework, what is pending, what the user must supply (full text: logbook 13.47)
**Status.** Software, performance and the research evaluation are complete against the supported scope (1,143 supported requests, 99 refusal entries; suite 386 passed, 2 skipped; API check 23 of 23; browser check 19 of 19). Phase 1 documents are frozen and verified unchanged. The Phase 2 data pack is complete (`phase2/results/DATA_INDEX.md`, `phase2/screenshots/`). **Not done, on purpose (the user deferred them to the final stage):** the paper, the report, and the Phase 2 deck, guide, brief, explainer, survey update and diary. **Nothing after commit `0484653` is committed**; commit only when the user says so; no attribution lines.
**Failed or went wrong this session (all fixed unless marked):** paper compile (unescaped `_`); a `pkill -f` that killed my own shell (stop by pid only); `borderline.py` spawn recursion; stale refusal tests; the novelty-measure test; two October result files removed by `git rm` (re-added); `chain2.sh` code step; API 503 when a small request runs out of layouts (now 409); overload starvation (now least-used-first plus preemption); `failure_breakdown.py` blocked by the refusal list; **a page freeze when 2 or more living rooms were chosen (the "Auto-sized grid" caption ran a grid search on the page thread)**; flaky browser-check steps; screenshot script. **Open:** the one earlier concurrent-browser miss (probable cause: the same page-thread grid search; not proven; 9 later concurrent generations passed); October data not recoverable (23 Oct `results/exp_scorer_ablation.csv`, 27 Oct `data/generated/`).
**Rework needed (final stage):** `phase2/paper` and `phase2/report` still quote 844 supported, 92 refused, 368 tests, 17 live checks and the "outside the cache" limit: update to 1,143, 99, 386, 23 and 19, the closed scope, API 409, the scheduling, the page-freeze fix; bring in the new E1 to E5, API latency, resource use, failure breakdown and living-room sweep; re-check every "N-WFC about 2x slower" sentence (now 1.03x edge-only at 46x46, 0.82x with Layer 2); use `phase2/screenshots/` for Appendix B; page-break checks; confirm the October paper figure assumption; regenerate `phase2/results/environment_full.json` and `DATA_INDEX.md` after the next commit; minor: "90 tiles" docstrings in `experiments/e1`-`e5`, a harmless Arrow warning in the Streamlit log.
**Pending, in order:** (1) the user's go-ahead and data; (2) commit when told; (3) paper and report; (4) the Phase 2 deck, guide, brief, explainer, survey update, diary (the user chooses which); (5) optional future work in `docs/FUTURE_WORK.md` (not implemented).
**Needed from the user:** author affiliations, e-mails and designations (including L. Mathew and J. John); author order and corresponding author; target venue and page limit; code-availability line; ResPlan authors and venue; base-paper pages (892-902 or 892-904); the `[TO CONFIRM]` submission details; what "data from my end" is; which Phase 2 documents to write; which documents take the new title; Phase I or II on the title page; for a Phase 2 deck the authors, the "paper drafted" line, the applications wording and the hardware line; the Appendix B theme; permission to install python-pptx; whether to add a Phase 2 pointer to the (Phase 1) root README; whether any web-search reference may be added after the user has read it (none is in the project files and none was added); when to commit.
**Discussed in chat (nothing edited):** effect of the app work on the paper; what the paper is about (one thesis: N-WFC + macro planner + independent validator; the 60 s limit, no-repeat record, share codes and exports are engineering); difference from the base paper (text overlap 4.1% at 4-word runs, 2.8% at 6, 2.0% at 8; contribution difference is a reading, not a percentage); what looks novel (web search only, not a review; Hierarchical WFC is the closest work); completion estimates; the three remaining limits (all closed on 13 Dec).
**Processes:** I stopped only what I started. The user's own Streamlit (pid 97656) was not running at the end and I did not stop it; the old spawn workers under the user's systemd session (about 15 h old) are theirs.

## 4. RESOLVED 23 Oct — fallback-grid failures (restricted range)
Full check of all 261 fallback requests (seed 1; `results/fallback_check_all_2026-10-23.txt`): 50 had hard-rule
violations (49 with 2 kitchens; 30 with 1-2 bedrooms; slowest 141 s). Decision (made by the assistant, user said "do
what you think is best"): refuse those 50 exact mixes via `data/unsupported_requests.json` (floors, bed, bath,
kitchen, balcony), checked by `multi_floor.unsupported_reason` in the generator, API (422) and app. Tests on 23 Oct:
fast 224 passed, 2 skipped; slow 34 passed. Only seed 1 was tried, so some refused mixes may work with other seeds.
Commit `876845c` was not reverted (its cache is still valid). Committed as `7ce1ff9`. Report updated 23 Oct (Chapter 4 now says 886 supported, 50 refused; still 29 pages, max 35% blank).
Full analysis: `PROJECT_LOGBOOK.md` section 13; per-request results in `results/fallback_check_all_2026-10-23.txt`.

## 4b. Done 23 Oct (after section 4)
* "Schematic concept only" notice: drawn on every rendered figure (`visualize.SCHEMATIC_NOTICE`, so PDFs and API PNGs
  carry it), shown as a banner in the app, and a `notice` field in the API response. Tested.
* Building time budget: retries now get `deadline=started+45 s` (each floor's search is capped at its share, min 5 s).
  A hard cap on the first attempt or on the planner's re-plan loop was tried and REJECTED: it made a supported request
  (3f, 3 bed, 6 bath, 2 kitchens, 2 balconies, seed 1) break 2 hard rules, so the first attempt can still exceed 45 s
  (about 40-57 s measured on the slowest supported mixes; the former 150 s cases are now refused). Full suite: 258 passed, 2 skipped. Commit `d304b66`.

## 4c. Research paper draft (23 Oct)
`paper/paper.tex` (IEEEtran, 10 pages, acknowledgement "None", compiles with tectonic; `paper/paper.pdf`). Authors: Baju, Mathew, John. Items marked
[TO CONFIRM] in bold (affiliations, emails, acknowledgement, base-paper page range, ResPlan authors) await the user.
New evidence: E1-E5 re-run 23 Oct (`data/generated/`, N-WFC slower than WFC at every size, 0 exterior backtracks);
scorer on/off (`experiments/scorer_ablation.py`, `results/exp_scorer_ablation.csv`): identical layouts in all 80 pairs,
scorer only adds 1.5-2.3x time. Not committed.

## 5. Pending work, in priority order (full table: `PROJECT_LOGBOOK.md` section 13.5; **historical (Oct): the current list is in 3m and logbook 13.47 E**)
Order = deadlines (report due 26 Oct; final review 27-28 Oct), then risk to deliverables, then value.
0. **DONE 25 Oct (uncommitted): random generation now uses macro-zoning.** Random mode draws a supported request from the seed (`draw_random_request` in `app.py`) and uses the planner paths. Checked: 8 seeds in the real app; 50 of 50 clean on the independent validator after adding a bedroom minimum (`2*floors-1`; 3 of the first 20 had failed); fast suite 224 passed. Report section 3.11 updated (54 pages). STILL TO DO: replace the Appendix B app screenshots if they show the old Plan size slider (needs new screenshots from the user), and smoke-test the app by hand. Details: `PROJECT_LOGBOOK.md` 13.23.
1. **DONE 25 Oct: report brought in line with the 23 Oct work** (Chapter 3 app/service section, Chapter 4 E1-E5 re-run, scorer test and room shares, conclusion, abstract) and given an Appendix (A timeline, B app screenshots, C publication proof of the IJERA survey, submission 523, 25 Oct; the department vision/PO page from the template report is the last page). Chapter 2 was later rewritten from the seven survey papers and a Scope section added (25 Oct); now 54 pages (floor-plan figures moved from Chapter 4 to Appendix B), lists/abbreviations each on a new page by request. Two things to confirm with the user: the authors listed in Appendix C (Alfred Joseph Baju and Ms. Linsa Mathew, taken from the survey file) and whether the report title page should say Phase I.
1b. **Code part DONE 8 Dec (logbook 13.35). Documents mostly updated 12 Dec (logbook 13.43: BENCHMARKS.md, README, paper, report); the deck, guide, Gemini brief, explainer, survey and diary remain.** Original note: update every document that says N-WFC is about 2x slower, the scorer costs 1.5-2.3x, or quotes the old E/B/C/D tables: report (`intro.tex`, abstract, conclusion, diary), paper, survey (both copies), README (line 131; stale-test note line 159; test times lines 26-27), `docs/BENCHMARKS.md`, guide, deck slides 3 and 15, explainer, Gemini brief. Quote `results/TABLES.md`, not the scratch figures.
2. **Smoke test: mostly DONE 8 Dec** (API generate, refusal 422 and repeat-request checked; app generate through AppTest; earlier AppTest runs covered 1-3 floor maxima, refused mixes, random mode). Not checked: a real browser and the PDF export content. Needs the user's eyes.
3. **Close the paper's placeholders (needs the user):** affiliations, e-mails, designations, author order and
   corresponding author, base-paper page range (892-904 written), ResPlan authors/venue, target venue and page limit,
   code-availability line. Then re-compile, re-check the 10-page length.
4. **Consistency pass:** diary weeks 16-17 (written as planned) and the four log files after items 1-3.
5. **Commit the uncommitted deliverables only when the user says so** (do not ask again). Code only when every test
   and run is clean.
6. Clean-ups: "90 tiles" in the E-script docstrings DONE 8 Dec; README test counts and the stale two-tests note still to fix (now 262 passed, 2 skipped, about 7 min for the full suite).
7. Speed up the first-time grid search (plan memo keyed by (counts, forced stair, seed); per-candidate submission
   instead of `pool.map` batches of 8; worker cap above 8 on 16 cores; share ground-floor plans in the prebuild). Keep
   chosen grids identical; do not time anything while a prebuild runs. Not needed for the 886 cached requests.
8. ~~Re-test the 50 refused mixes with more seeds~~ closed 8 Dec: 17 of 17 sampled fail on several rules (13.37). (Old note: one mix passed with seed 1.) After the 8 Dec fix one mix passes with seed 1 (2 floors, LIV 1, BED 3, BATH 3, KIT 2, BALC 3); a multi-seed test would decide 887/49 against 886/50 (a change means a cache rebuild and new counts in the documents). Optional.
9. ~~One door per room~~ **DONE 8 Dec** (`src/door_trim.py`, logbook 13.37).
10. Corridors across floors: **alignment done 8 Dec** (13.37); a single thin network remains future work (decision D6).
11. Engineering and research, see section 3f: ~~reproducibility seed table~~ (done 12 Dec, 3h); more seeds/trials for E1-E5 and the benchmarks (last, after the code is final); ResPlan-based macro-plan ranking (untested);
    origin of the door look-ahead (unrecorded).
Known and accepted: a first building attempt can take 40-57 s on the slowest supported mixes; capping the planner's
re-plan loop broke hard rules (see section 4b). Any change that cuts search effort must be re-checked on known
supported requests with the validator.

## 5b. Literature survey paper (24 Oct)
`survey/survey.tex` (IJERA template, 7 pages, literature review centred on the project topic, five sources: Nie, Zzyzek, Babin, Alaka, Liu), built with tectonic; figures by `survey/make_figs.py`. Author/guide details as in the sample survey; corresponding author assumed to be Alfred (confirm). Review copy should have no author names per the journal's blind-review rule, while the sample shows names; user asked for the sample's layout, so names are included (confirm). Works other than the base paper and ResPlan are described only as the base paper describes them. Base-paper pages are 892-902; `paper/paper.tex` still says 892-904 and should be corrected. Not committed.

## 6. Deliverables made for the college (`report/` and `paper/`, none committed)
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
* The report (updated 23 Oct) says grid choices were precomputed for 886 supported requests and that 50 were refused. If the
  supported range changes again, update Chapter 4 "Generation Time for Large Requests", the conclusion and the paper,
  then re-measure blank space (`report/tools/measure_blank_space.py`).

## 7. How to work here
* Python: use `../venv315/bin/python` from the project root (since 8 Dec; the venv is
  `/var/home/alfredbaju/Desktop/Code/MainProject/venv315`; the old `../venv` is broken on Python 3.15). Requirements were installed from
  `requirements-dev.txt` and `requirements-api.txt`.
* Run the app from a terminal: `cd /var/home/alfredbaju/Desktop/Code/MainProject/nwfc-floorplan && source ../venv315/bin/activate && streamlit run app.py` (or without activating: `../venv315/bin/streamlit run app.py`); API: `uvicorn api:app --app-dir src --port 8000`.
* Time one request: call `generate_multi_floor_building(ts, num_floors=N, room_counts=req, seed=S)` with
  `logging.INFO` to see grid choice and attempts. To force a cold grid search set `NWFC_NO_PREBUILT=1` and use
  a request not in `data/grid_cache.json`.
* Do not edit `src/zoning.py` while a prebuild is running (child processes re-import it).
* The sandbox has been reset before and lost uncommitted work. Because commits are gated by rule 1, tell the
  user when important uncommitted work exists instead of silently committing it.

## 8. Document map
* `docs/PROJECT_LOGBOOK.md` — dated history (IST), phases, algorithms, problems, completion estimate, and
  sections 12 (21 Oct evening) and 13 (23 Oct-8 Dec; 13.26-13.34 are the 26-27 Oct entries, 13.35-13.38 are 7-8 Dec; 13.38 is the work-left/ideas/decisions summary; 13.39-13.47 are 12-13 Dec: themes, ideas 1-7, 60 s limit, benchmarks, supported scope, Phase 1/2, data pack, and 13.47 the end-of-session status, failures, rework, pending work and data needed from the user). `docs/CODE_CHANGE_LOG.md` — per-commit changes (generated).
  `docs/CHANGE_OVERVIEW.md` — summary with line references into the logbook.
* `phase2/docs/ARCHITECTURE.md`, `phase2/docs/BENCHMARKS.md`, `phase2/docs/README.md` — how the system works and the measured results today (Phase 2). The same-named files in `docs/` and the root are the frozen October text (Phase 1). Data: `phase2/results/DATA_INDEX.md`.
* `PROJECT_HANDOVER.md` (root) — an older handover (17 Oct); where it disagrees with this file, trust this file.
* `docs/NWFC_Project_Presentation.pptx` / `.pdf` (final-review deck), `docs/NWFC_Presentation_Explained.pdf` (detailed explanation of each slide), `docs/GEMINI_VIDEO_BRIEF.md` (video prompt), `docs/PRESENTATION_GUIDE.md` (presenter guide; see section 3b), `docs/explainer/` (explainer source).
