# Future work and ideas (referenced, not implemented)

Decision of 12 Dec 2026: the working software, the performance work and the research evaluation are completed
against the supported scope below. **Nothing on this page is implemented.** Each item says what it is, why it was
left, what it would cost and which document records it, so a later session (or a reader of the report) can pick it up.
Items are not in priority order.

## Scope the project is complete against

* 1 to 3 floors; 0 to 8 bedrooms (the API requires at least 1), 0 to 8 bathrooms (at most 2 per bedroom), 0 to 2 kitchens, one living room per
  floor (the app also accepts 0 to 12 on one floor), 0 to 3 balconies on upper floors.
* **Supported (guaranteed) space:** the 844 requests in `data/grid_cache_prebuilt.json` that passed every hard rule in two full passes through the app's path
  (`results/FULL_SPACE.md`); 92 further mixes (50 from 23 Oct, 42 from the 13 Dec sweep) are refused with a reason and nearest-supported suggestions.
* **Allowed but not guaranteed:** requests the UI accepts that are outside the cache (no bedroom, no bathroom, no
  kitchen, several living rooms). They are generated within the time limit, and the page says when a layout breaks a rule.
* Layouts are schematic concept plans, not building-code compliant; rectangular footprint; fixed room sizes per type.

## Ideas, grouped

### Layout quality and variety
| # | Idea | Why not now | Cost / risk | Recorded in |
|---|---|---|---|---|
| F1 | **Variable room sizes** (a size profile per seed, e.g. a larger master bedroom), to give small requests more visibly different layouts. | Measured 12 Dec: searching more macro plans adds no variety (1 floor 3/3/1: 5 layouts differ by 10% in every setting); the limit is the fixed size per room type. | Changes the layout of every seed (share codes `NWFC1-...`, the reproducibility table, report/paper figures and experiments would change; a new share-code version `NWFC2` is needed); the sizes sit on the share rules; about 9 h of grid prebuild per profile. | logbook 13.38 (D1), 13.41, 13.42 |
| F2 | **One thin corridor network across all floors** (today: corridors are aligned between floors, not one network). | Highest-risk change: touches the planner and the solver. | High; may reduce the pass rate. | logbook 13.37, HANDOFF 5 item 10 (D6) |
| F3 | **Looser grid for large one-floor requests** (more arrangements). | Needs a cache change. | Batch with F1/F4 so only one prebuild is paid. | logbook 13.38 (D3) |
| F4 | **A planner that accepts the 92 refused room mixes** (50 mostly with two kitchens and few bedrooms; 42 with few rooms spread over 2-3 floors, where the corridor exceeds its cap, and a few very heavy mixes). | 17 of 17 sampled mixes failed on several rules in re-checks. | A planner redesign for that case. | logbook 13.37, `data/unsupported_requests.json` |
| F5 | **Rank macro plans with ResPlan statistics** instead of only rescaling tile weights (the learned scorer changed no layout). | Untested idea. | Needs a model that sees whole plans, not pairs of room types. | paper, "Learned scorer" section; logbook 13.37 |

### Coverage
| # | Idea | Why not now | Cost / risk | Recorded in |
|---|---|---|---|---|
| F6 | 4 or more floors. | Works in a scratch copy (valid, 106 s) but needs limits lifted in `multi_floor.py`, the app and the API, a several-hour prebuild and tests. | Medium. | logbook 13.38 (D2) |
| F7 | More than one living room per floor, balconies on the ground floor, non-rectangular footprints, a room pinned to a side. | Each is a planner redesign and may not reach the reliability of the supported set. | High. | logbook 13.38 (D4) |
| F8 | Windows, furniture, building-code rules. | Out of scope: the tile set has no window tiles; plans are schematic. | Large. | README "Known limitations" |

### Engineering and use
| # | Idea | Why not now | Cost / risk | Recorded in |
|---|---|---|---|---|
| F9 | **Faster grid search** for new request types (a plan memo keyed by counts, forced stair and seed; hand candidates to workers one at a time; more than 8 workers; share ground-floor plans in the prebuild). | Not needed for the 844 supported requests; the app bounds the search to 20 s and the API to its limit. | Medium; chosen grids must stay identical. | HANDOFF 5 item 7, logbook 13.38 |
| F10 | Edit and regenerate: lock a floor or room and regenerate the rest. | Not requested. | Medium (planner needs forced positions for a whole room). | logbook 13.38 |
| F11 | DXF export for CAD tools (SVG, PNG, PDF and JSON exist). | Not requested. | Small to medium. | logbook 13.38 |
| F12 | A per-user layout record and a server-wide one for the API (today the record is per machine and in memory for the API). | Single-user project. | Small, needs a store and an identity. | `docs/ARCHITECTURE.md` |
| F13 | Browser end-to-end checks in continuous integration (the script exists; Playwright is not a project dependency). | Needs a browser in CI. | Small. | `experiments/e2e_browser_check.py` |
| F14 | A compiled implementation of the solver. | The project is pure Python; the time limits are met. | Large. | README "Known limitations" |
| F19 | **Make the requests outside the grid cache reliable** (no bedroom, no bathroom, no kitchen, several living rooms; the UI accepts them). | Measured 13 Dec: in an 80-request sample 38 returned a rule-passing layout and 26 returned nothing before the deadline; the time limit always held. Needs a prebuild and probably planner changes (no kitchen, no bedroom). | Medium to high; a several-hour prebuild. | `results/FULL_SPACE.md` section 3 |
| F20 | **Fair sharing of the API workers under overload** so an ordinary request is not answered 503 while several slow uncached ones are running (today every request is answered within the limit, but the ordinary one can still get 503). | Needs per-request worker budgets; the time limit is already kept. | Small to medium. | `experiments/api_live_check.py` (overload check), `docs/ARCHITECTURE.md` |

### Research
| # | Idea | Why not now | Cost / risk | Recorded in |
|---|---|---|---|---|
| F15 | Review of the generated plans by architects; check of the room-share limits against building practice. | Needs outside people. | Needs people, not code. | paper, "Threats" section |
| F16 | Evidence from more than one machine, more tile sets and (if the tile set grows) a re-check that it stays subcomplete. | One author, one machine. | Needs hardware and time. | `docs/BENCHMARKS.md` "Limits of this evidence" |
| F17 | A scorer trained on a task richer than pair plausibility. | Pair plausibility with eight room types is close to a lookup table; the scorer changes no layout. | Needs data and a new model. | paper, "Learned scorer" section |
| F18 | Record where the door look-ahead in the solver came from. | Unrecorded in the early log. | Documentation only. | HANDOFF 5 item 11 |

## How a future session should use this page

1. Pick an item; read the logbook section named in the last column.
2. Items that change layouts (F1, F3, F4, F7) invalidate share codes and every figure: do them together, bump
   `GRID_CACHE_VERSION` and the share-code version once, run one prebuild, then re-run `experiments/benchmarks.py`,
   `experiments/full_space_sweep.py` and `experiments/reproducibility_table.py`, and update the documents.
3. After any change: `python -m pytest -q`, `python experiments/e2e_browser_check.py`,
   `python experiments/api_live_check.py`, then add an entry to `docs/PROJECT_LOGBOOK.md`.
