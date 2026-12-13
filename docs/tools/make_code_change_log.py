# Usage (from the project root): python3 docs/tools/make_code_change_log.py   -> rewrites docs/CODE_CHANGE_LOG.md from git history + code_change_log_partA.md
# Add a CUSTOM entry below for any commit whose message is too thin, and update the Part C text at the bottom.
import re, subprocess, datetime as dt, os
S = os.path.dirname(os.path.abspath(__file__))
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout
def conv(s):
    def f(m):
        d, mon, h, mi = m.groups()
        t = dt.datetime.strptime(f"2026 {mon} {d} {h}:{mi}", "%Y %b %d %H:%M") + dt.timedelta(hours=5, minutes=30)
        return f"{t.day} {t.strftime('%b')} {t:%H:%M}"
    return re.sub(r"\{\{(\d{1,2}) (\w{3}) (\d\d):(\d\d)\}\}", f, s)

CUSTOM = {"9cd73fe": """Authored between 19 Oct 10:56 and 21 Oct 16:07 (exact times unknown; one commit holds all of it). Items 1-12 were already in the working tree at the start of the 21 Oct session; items 13-18 were made on 21 Oct.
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
18. Docs: `docs/ARCHITECTURE.md` +26 lines (living minimum, bathroom-on-edge, entrance swap, "Crowded buildings" section); `README.md` coverage sentence updated; `docs/HANDOFF.md` created (75 lines).""",
"21ec884": "Adds `TestSupportedRange` (6 parametrised cases: 9 bedrooms, 9 bathrooms, 3 kitchens, 4 balconies, bathrooms over 2 per bedroom, 4 floors; each must raise ValueError) to `tests/test_new_features.py`; HANDOFF note updated.",
"cc69c67": "Appends the 'Grid search code review' section to `docs/HANDOFF.md`: cost model of `_evaluate_grid_candidate` / `_grid_quality_floors`; four unmeasured speed-up ideas; warning not to edit `src/zoning.py` while the prebuild runs.",
"94a3619": "Imports the shipped state as the first real commit: `app.py`, source, tests, ResPlan data and licence files, `context_scorer.npz`, E1-E5 outputs under `data/generated/`, `PROJECT_HANDOVER.md`. No per-change detail exists before this point.",
"c9c4c2c": "Adds `PENDING_CANDIDATE/` (candidate `nwfc.py`, `wfc_core.py`, `zoning.py`, a 832-line patch against the shipped files, three evaluation scripts, checksums) marked unvalidated. `.gitignore` trimmed by 3 lines.",
"30197ff": "Documentation only: adds `docs/PROJECT_LOGBOOK.md`, `docs/CODE_CHANGE_LOG.md` and `docs/CHANGE_OVERVIEW.md`.",
"0229a7b": "Documentation only: appends section 11 (completion status and estimated completion) to `docs/PROJECT_LOGBOOK.md`.",
"876845c": "Data and documentation: `data/grid_cache_prebuilt.json` now holds exactly the 936 current-version (`2026-10-21a`) grid choices (prebuild finished 517 of 517; 344 stale `2026-10-19o` entries removed). Fast suite then: 224 passed, 2 skipped, 0 failed. The licence note in the logbook and overview was corrected (ResPlan data CC BY 4.0, code MIT) and `docs/HANDOFF.md` was updated. NOTE: committed before the fallback-grid sample check, which later found 5 of 14 sampled fallback requests with hard violations (see `docs/HANDOFF.md`).",
"7ce1ff9": """Made 23 Oct after the full check of the 261 fallback-grid requests (`experiments/check_fallback_grids.py`, seed 1): 50 broke a hard rule (49 with two kitchens), so those exact mixes are now refused.
1. `data/unsupported_requests.json` (new): the 50 mixes as [floors, bedrooms, bathrooms, kitchens, balconies].
2. `src/multi_floor.py`: new `unsupported_reason(num_floors, room_counts)` (lazy load of the file; empty set if it is missing) and a call to it at the end of `_check_supported`, so `generate_multi_floor_building` raises ValueError for a refused mix; `import json` added.
3. `src/api.py`: `/generate` returns HTTP 422 with the reason for a refused mix. `app.py`: the same check shows an error and stops.
4. `tests/test_new_features.py`: one more `TestSupportedRange` case (2 floors, 1 bed, 1 bath, 2 kitchens).
5. Data: `results/fallback_check_all_2026-10-23.txt` (all 261 results), `results/fallback_check_2026-10-21.txt` (earlier sample of 14). `docs/HANDOFF.md` rewritten for the decision. Tests before the commit: fast 224 passed, 2 skipped; slow 34 passed.""",
"d304b66": """Made 23 Oct (evening). Two items.
1. "Schematic concept only" notice: `src/visualize.py` new `SCHEMATIC_NOTICE`, drawn by `render_floor_plan` under every figure (so PDFs and API PNGs carry it); `app.py` shows it as an info banner under the title; `src/api.py` `GenerateResponse` has a `notice` field with that text; new test `test_schematic_notice_on_figures_and_api`.
2. Building time budget: `src/multi_floor.py` `_generate_building(deadline=...)` caps each floor's search at its share of the time left (never below the new `MIN_FLOOR_BUDGET = 5.0` s); `generate_multi_floor_building` passes `deadline=started + BUILDING_TIME_BUDGET` for every attempt after the first. A hard cap on the first attempt and on the planner's re-plan loop (`src/zoning.py`) was tried and reverted: it made a supported request (3 floors, 3 bed, 6 bath, 2 kitchens, 2 balconies, seed 1) break 2 hard rules.
Tests: full suite 258 passed, 2 skipped before the commit (the new test passed alone).""",
"54f0360": "Empty scaffold: README and experiment stubs (e1, e2, e3) with zero content."}
KEEP = re.compile(r"^(src/|tests/|app\.py|experiments/|configs/|Dockerfile|requirements|pyproject|\.github|README|docs/[A-Z]|PENDING)")
out = []
rows = git("log", "--reverse", "--format=%h\x1f%ad\x1f%s\x1f%b\x1e", "--date=format:%d %b %H:%M").split("\x1e")
for r in rows:
    r = r.strip("\n")
    if not r: continue
    h, when, subj, body = r.split("\x1f", 3)
    out.append(f"### {when} IST — `{h}` — {subj}\n")
    detail = CUSTOM.get(h) or body.strip() or "(no message body; see the files and definitions below)"
    out.append(detail + "\n")
    stats = []
    for line in git("show", h, "--format=", "--numstat").splitlines():
        a, d, p = line.split("\t")
        if p.startswith(("data/", "docs/media")) or (KEEP.match(p) and not p.startswith("PENDING_CANDIDATE/eval")):
            stats.append(f"`{p}` (binary)" if a == "-" else f"`{p}` +{a}/-{d}")
    if stats: out.append("**Files:** " + "; ".join(stats[:24]) + ("; …" if len(stats) > 24 else "") + "\n")
    if h not in ("c9c4c2c", "94a3619", "54f0360", "9cd73fe", "21ec884", "cc69c67"):
        defs, seen = [], set()
        cur = None
        for l in git("show", h, "--format=", "-U0", "--", "src", "tests", "experiments").splitlines():
            if l.startswith("+++ "): cur = l[6:]
            m = re.match(r"^\+\s*(def \w+|class \w+|[A-Z][A-Z_0-9]+ *(?::[^=]*)?=.*)", l)
            if m and cur:
                t = m.group(1).split("(")[0].strip() if m.group(1).startswith(("def", "class")) else m.group(1)[:90]
                k = (cur, t)
                if k not in seen: seen.add(k); defs.append(f"`{cur}`: `{t}`")
        if defs:
            out.append("**Definitions added or changed (excerpt):** " + "; ".join(defs[:16]) + ("; …" if len(defs) > 16 else "") + "\n")
head = f"""# Code Change Log — fine-grained

All times **IST (UTC+5:30)**. Companion to `PROJECT_LOGBOOK.md`; summary in `CHANGE_OVERVIEW.md`.
No full code is reproduced; where code is quoted it is only a short excerpt (an identifier, a constant, or a one-line signature).

**Reliability of each part**
* **Part A (10 Jul – 17 Oct):** from the original project log only; no code history exists; unverified.
* **Part B (12 Jul scaffold; 17 Oct – 24 Oct):** from git commits (`git log`, `git show --numstat`, added definitions). Commit messages are quoted as the recorded intent; the "Definitions" lines were extracted mechanically from added lines and may list helpers that were only moved or renamed.
* One commit (`9cd73fe`) bundles work from several days; it is broken down by hand using its diff.

"""
partA = conv(open(os.path.join(S, "code_change_log_partA.md")).read())
tail = """## Part C — State not in any commit (at time of writing, 25 Oct)

* Uncommitted: `docs/` log files (this file, `PROJECT_LOGBOOK.md`, `HANDOFF.md`, `CHANGE_OVERVIEW.md`), `docs/tools/`, the whole `report/` folder (LaTeX report, preview PDF, diary, helper scripts), the new `paper/` folder (IEEE-format research paper draft, `paper.tex`, `paper.pdf`, `figs/`), `experiments/scorer_ablation.py`, `results/exp_scorer_ablation.csv`, `results/scorer_ablation_2026-10-23.txt`, `results/prebuild_2026-10-21.log`, and the re-run outputs of E1-E5 under `data/generated/` (23 Oct; they overwrite the 25 Aug outputs, which remain in git).
* 25 Oct: project report updated (no source code changed): `report/intro.tex` (prototype application and service section, 886 supported / 50 refused, retry budget, E1-E5 re-run and scorer on/off results, room shares, conclusion and future work), `report/abstract.tex`, new `report/Appendix.tex` (timeline, application screenshots in `report/figs/app/`, publication details, department page `report/figs/dept_page.pdf`), `report/Main.tex` (pdfpages, xcolor table option, etoolbox, smaller list spacing so no page is over 40% blank), `report/abbrevations.tex`; `report/Main_preview.pdf` rebuilt. Later on 25 Oct: Chapter 2 rewritten from the seven survey papers, Scope section added to Chapter 1, references 9-12 added (`report/bibilo.tex`), lists and abbreviations each on a new page (`report/Main.tex`); 52 pages. Then the ten floor-plan figures were moved from Chapter 4 to Appendix B (`report/intro.tex`, `report/Appendix.tex`); 53 pages.
* 25 Oct: PRIORITY CONCERN recorded, no code changed: random generation (exact counts off) has no macro-zoning; evidence image `docs/media/random_generation_no_macrozoning_2026-10-25.png`; see `PROJECT_LOGBOOK.md` 13.21 and `HANDOFF.md` section 5 item 0.
* 25 Oct (evening): FIXED random mode, uncommitted. `app.py`: the 'Plan size' slider and the plain `solve_nwfc` path are no longer reachable; with 'Control exact room counts' off, new `draw_random_request(rng)` draws floors (1-3) and supported room counts from the seed (bedrooms from `2*floors-1` to 6, bathrooms up to 5, one kitchen, 0-2 balconies on upper floors, refused mixes skipped) and sends them through the same macro-planner paths as exact mode. The drawn request is shown to the user. Checks: 8 seeds through the real app (Streamlit AppTest) with no errors; 70 drawn requests through `generate_multi_floor_building` and the independent validator: first 20 seeds had 3 with hard violations (all 1-2 bedrooms on 2-3 floors), after the bedroom floor was added 50 of 50 clean; fast suite 224 passed, 2 skipped.\n* `data/grid_cache.json` (runtime cache) is updated by any live generation that needed a fresh grid search.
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
"""
open("/var/home/alfredbaju/Desktop/Code/MainProject/nwfc-floorplan/docs/CODE_CHANGE_LOG.md", "w").write(head + partA + "\n## Part B — From git (the 12 Jul scaffold commit, then 17 Oct – 24 Oct)\n\n" + "\n".join(out) + "\n" + tail)
