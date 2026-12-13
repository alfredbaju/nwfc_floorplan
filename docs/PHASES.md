# Phase 1 and Phase 2

Decision of 13 Dec 2026: the work and the documents are grouped into two phases. **Phase 1 documents and data are frozen and are not
edited again**; changes to the project since November are reported in new **Phase 2** documents and data, which live under `phase2/`.
(The four living logs, `docs/HANDOFF.md`, `docs/PROJECT_LOGBOOK.md`, `docs/CHANGE_OVERVIEW.md` and `docs/CODE_CHANGE_LOG.md`, are updated as work happens
and are the only files outside `phase2/` that describe both phases.)

## Phase 1 (to 26-27 Oct 2026): the first submission and review

Kept exactly as they were (the files are identical to the commits `d304b66` and `191ee5c`; their numbers are the October numbers):

| Document or data | Where |
|---|---|
| Project report (54 pages) and its preview PDF | `report/` (`Main.tex`, `Main.pdf`, `Main_preview.pdf`, `intro.tex`, `abstract.tex`) |
| Project diary | `report/Project_Diary.tex`, `report/Project_Diary.pdf` |
| Research paper draft (10 pages) | `paper/` |
| Literature survey and its copies | `survey/` |
| Final-review deck, presentation guide, Gemini video brief, explainer | `docs/NWFC_Project_Presentation.pptx/.pdf`, `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/`, `docs/NWFC_Presentation_Explained.pdf` |
| README, architecture notes, benchmark report (October text) | `README.md`, `docs/ARCHITECTURE.md`, `docs/BENCHMARKS.md` |
| October benchmark data and logs | `results/` (benchmark CSVs and plots, `TABLES.md`, `environment.json`, `prebuild_2026-10-21.log`, `scorer_ablation_2026-10-23.txt`, fallback-grid checks) |

October numbers (as they stand in those documents): 886 supported requests and 50 refused; N-WFC about 2x slower than baseline WFC;
80% of buildings passing on the dense two-floor request; generation 0.6 to 6 s; 258 tests passed, 2 skipped; trials of 10 to 20.
They describe the project as it was on those dates and must not be "corrected" to match later numbers.
(`report/wfc_vs_nwfc.png` and `paper/figs/wfc_vs_nwfc.png` are the October figure, recovered on 13 Dec after an in-place edit on 12 Dec was undone; the restored
report is word for word the 26 Oct PDF. The code the October numbers came from is `d304b66`, with the grid cache of 21 Oct.)

Not recoverable: the October 23 `results/exp_scorer_ablation.csv` (the text summary `results/scorer_ablation_2026-10-23.txt` remains) and the October 27 contents of `data/generated/`
(the E1 to E5 outputs there were overwritten on 7 Dec by a re-run of those scripts, before the two-phase decision; Phase 2 writes them to `phase2/results/e1_e5/`).

## Phase 2 (since November; work logged from 7 Dec 2026): the improved system and its evidence

| Document or data | Where |
|---|---|
| README, architecture notes, benchmark report, reproducibility table (current code) | `phase2/docs/README.md`, `ARCHITECTURE.md`, `BENCHMARKS.md`, `REPRODUCIBILITY.md` |
| Data pack for the final report: benchmarks, whole-space sweeps, E1 to E5, API latency, resource use, failure breakdown, environment, code and test counts | `phase2/results/` (index: `phase2/results/DATA_INDEX.md`) |
| Screenshots and exports for the report appendix, with a manifest of request, seed and share code | `phase2/screenshots/` |
| Future work and ideas (referenced, not implemented) | `docs/FUTURE_WORK.md` |
| Phase 2 research paper (11 pages), draft | `phase2/paper/` (waits for the final stage and the author's data) |
| Phase 2 project report (56 pages), draft | `phase2/report/` (same structure as `report/`; no diary yet; waits for the final stage) |
| Phase 2 deck, presentation guide, video brief, explainer, survey update, diary | not written yet (final stage) |

Phase 2 numbers (13 Dec 2026): **1,143 supported requests** (844 with one living room per floor and 299 one-floor requests with 2 to 4 living rooms) and **99 refused entries**;
two full passes through the app's path returned a rule-passing layout for every supported request (844 of 844 twice; 299 of 299 on the second pass of the living-room set;
mean 8 to 9 s, slowest 48.4 s); N-WFC/WFC time ratio 1.44 falling to 1.03 with edge matching only and 0.97 to 0.82 with Layer 2 on; every benchmark request
passes every hard rule; 386 tests passed, 2 skipped (full suite, 13 Dec); trials of 24 to 60 per configuration; generation always within 60 s and layouts never repeated.

## Rules for working from here

1. Never edit a Phase 1 document or data file. New reports, decks, guides, diaries and data go under `phase2/` (or a clearly named Phase 2 file).
2. A Phase 2 document may copy text from a Phase 1 one, but takes its numbers from `phase2/results/` and `phase2/docs/BENCHMARKS.md`.
3. The experiment scripts write to `phase2/results/` (override with `NWFC_RESULTS_DIR`), never to `results/`.
4. The four living logs are updated as work happens (see `docs/HANDOFF.md` section 1).
5. Still to be written as Phase 2 documents, at the final stage and with the author's data: the paper and report (drafts exist), the deck, presentation guide, video brief, explainer, survey update and diary.
