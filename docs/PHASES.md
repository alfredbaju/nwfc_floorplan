# Phase 1 and Phase 2

Decision of 13 Dec 2026: the work and the documents are grouped into two phases. **Phase 1 documents are frozen and are not
edited again**; changes to the project since November are reported in new **Phase 2** documents.

## Phase 1 (to 26-27 Oct 2026): the first submission and review

Documents (kept exactly as they were; their numbers are the October numbers):

| Document | Where |
|---|---|
| Project report (54 pages) and its preview PDF | `report/` (`Main.tex`, `Main.pdf`, `Main_preview.pdf`, `intro.tex`, `abstract.tex`) |
| Project diary | `report/Project_Diary.tex`, `report/Project_Diary.pdf` |
| Research paper draft (10 pages) | `paper/` |
| Literature survey and its copies | `survey/` |
| Final-review deck, presentation guide, Gemini video brief, explainer | `docs/NWFC_Project_Presentation.pptx/.pdf`, `docs/PRESENTATION_GUIDE.md`, `docs/GEMINI_VIDEO_BRIEF.md`, `docs/explainer/`, `docs/NWFC_Presentation_Explained.pdf` |

October numbers (as they stand in those documents): 886 supported requests and 50 refused; N-WFC about 2x slower than baseline WFC;
80% of buildings passing on the dense two-floor request; generation 0.6 to 6 s; 258 tests passed, 2 skipped; trials of 10 to 20.
They describe the project as it was on those dates and must not be "corrected" to match later numbers.
(`report/wfc_vs_nwfc.png` and `paper/figs/wfc_vs_nwfc.png` are the October figure, restored on 13 Dec after an in-place edit on 12 Dec was undone; the restored report is word for word the 26 Oct PDF.)

## Phase 2 (since November; work logged from 7 Dec 2026): the improved system and its evidence

| Document | Where |
|---|---|
| Phase 2 research paper (11 pages) | `phase2/paper/` |
| Phase 2 project report (56 pages) | `phase2/report/` (same structure as `report/`; no diary, deck or survey yet) |
| Benchmarks, whole-space sweep, future work | `docs/BENCHMARKS.md`, `results/TABLES.md`, `results/FULL_SPACE.md`, `docs/FUTURE_WORK.md` |
| Living documents (describe the current code) | `README.md`, `docs/ARCHITECTURE.md`, `docs/HANDOFF.md`, `docs/PROJECT_LOGBOOK.md`, `docs/CHANGE_OVERVIEW.md`, `docs/CODE_CHANGE_LOG.md`, `docs/REPRODUCIBILITY.md` |

Phase 2 numbers (13 Dec 2026): 844 supported requests and 92 refused; two full passes through the app's path returned a rule-passing layout for all 844
(mean 8 s, slowest 43.5 s); N-WFC/WFC time ratio 1.44 falling to 1.03 with edge matching only and 0.97 to 0.82 with Layer 2 on; every benchmark request
passes every hard rule; 368 tests passed, 2 skipped; trials of 24 to 60 per configuration; generation always within 60 s and layouts never repeated.

## Rules for working from here

1. Never edit a Phase 1 document. New reports, decks, guides and diaries go under `phase2/` (or a clearly named Phase 2 file).
2. A Phase 2 document may copy text from a Phase 1 one, but takes its numbers from `results/` and `docs/BENCHMARKS.md`.
3. The living documents describe the current code and are updated as work happens (see `docs/HANDOFF.md` section 1).
4. Still to be written as Phase 2 documents when wanted: deck, presentation guide, video brief, explainer, survey update, diary.
