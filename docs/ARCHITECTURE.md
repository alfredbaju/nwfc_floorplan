# Architecture

How a request becomes a floor plan, which module does what, and how the
result is checked. Read the README first for setup and the rules the
generator enforces.

## The pipeline

```
request: room counts, floors, seed
   │
   ▼
grid choice        zoning.choose_shared_grid       one grid for all floors, cached
   │
   ▼  (per floor, ground floor first)
macro plan         zoning.plan_subgrid_assignment_best
   │               ├─ stair first, corridor ring and lane
   │               ├─ bedroom+bathroom suites          dense_placement.reserve_suites
   │               ├─ kitchen with corridor ring, balconies on the edge, entrance, living room
   │               ├─ repair: _regularize_living_room, _absorb_corridor_pockets, _expand_living_into_surplus
   │               ├─ score against the layout rules   score_macro_plan
   │               └─ trim spare corridor into rooms   _trim_corridor
   │
   ▼
tile solve         nwfc.solve_nwfc                 N-WFC restricted by the plan
   │
   ▼
repair             wall_cleanup, repair, entrance_cap, room_connections
   │
   ▼
FloorResult        multi_floor.generate_multi_floor_building
```

`zoning.solve_zoned_with_exact_counts` is the loop around "macro plan -> tile
solve": it re-plans until the plan is *clean* and under the corridor cap, solves,
and checks the room counts. The macro planner is cheap (~0.1-0.3 s); a tile solve
costs ~1 s, so anything that can be rejected on the plan is rejected there.

## Two representations, on purpose

* **Tile grid** (`list[list[str]]` of tile ids): what WFC produces. Edge codes on
  each tile say wall / door / open / corridor link.
* **Macro plan** (`dict[(row, col)] -> room type`): one cell per N-WFC subgrid.
  This is where room counts and layout rules are decided, because a rule like
  "the living room is a rectangle on the edge" is trivial on a 9x9 plan and very
  hard on a 28x28 tile grid.

A third view, `floorplan.FloorPlan`, is built from a finished tile grid for
checking and analysis (rooms, doors, adjacency and connection graphs).

## Who checks what

| Layer | Module | Purpose |
|---|---|---|
| During generation | `zoning._plan_is_clean`, `score_macro_plan` | reject or rank macro plans |
| After generation, inline | `validity.validate` | tile-level structural validity, reachability, Layer-2 compatibility |
| After generation, independent | `constraints.validate_floorplan` / `validate_building` | every layout rule on the finished tile grid, with a 0-100 quality score |

The independent checker deliberately shares no code with the generator's own
checks. That is what lets the benchmarks say "this version passes every rule",
and it found a real defect the generator's own checks had missed: a bedroom
missing one corner tile where bedroom, balcony and corridor meet.

## Tile boundary ownership

Neighbouring subgrids share one row and one column of tiles. Whichever subgrid is
solved first used to decide who owns the shared line, so identical rooms came out
a row of tiles different from each other. `nwfc._LINE_PRIORITY` now decides it:
living room, kitchen, bathroom, bedroom, balcony, with corridor always losing to
a room. Staircases keep the old first-solved rule, and balconies do too except
where a bedroom is involved (forcing ownership there made the solver backtrack
a lot).

## Layout variety and distinctness

`dense_placement.reserve_suites` packs bedroom+bathroom suites. With an rng it usually calls `_edge_suites`
(suites against the building edges, never more than two per edge, at a corner, at the far end or beside the
previous one with a one-cell gap), and otherwise picks among shelf widths within 35% of the most compact and
may rotate the whole block 90 degrees. All moves keep every bathroom flush against its bedroom and all
bathrooms the same size; the corridor cap and every other rule are checked on the result exactly as before.
The macro search interleaves varied and plain-packed candidates and shortlists the best of each kind, so a
tight grid always has proven candidates; grid choice and size adaptation use plain packing only
(`plain_only`). Requests with more bathrooms than bedrooms (double suites) use plain packing throughout.

## Bedroom proportions

Every bedroom's long side is 1.25 to 1.5 times its short side in finished tiles. This is checked three ways,
so it cannot slip through: the planner picks only valid shapes; `zoning._plan_is_clean` rejects any plan whose
bedrooms would come out wrong; and the validator (`bedroom_ratio`) measures the finished floor.

A bedroom of h x w subgrids is (3h+1) x (3w+1) tiles. A bathroom beside it takes the shared tile line (it
outranks the bedroom in `nwfc._LINE_PRIORITY`), so a bedroom with a bathroom on one side is one tile column
narrower, with one on each side two. `dense_placement.bed_dims` therefore picks a shape per kind (0, 1 or 2
bathrooms beside it; kinds 1 and 2 share a height so every bathroom, as tall as its bedroom, is the same
size). With an rng it draws among the valid shapes between the planned area and 1.6 times it, never smaller, so
a floor can find a shape that fits its grid without leaving space no room can fill. `zoning._bedroom_tile_dims`
predicts the finished size from the plan and equals the real one on every clean plan tested.

Consequences: `_trim_corridor` grows bedrooms and whole suites up to three strips at once (a shape change can
need that); bedrooms without any bathroom go through the suite packer too (the old sequential placer could
not guarantee a shape); and because upper floors must reuse the ground-floor staircase, a floor that cannot
meet the rules with it raises `PlanNotEligible` (strict mode of `solve_zoned_with_exact_counts`) and
`generate_multi_floor_building` retries the building from the ground floor with a derived seed, up to four
times, the last one fail-soft. Before, such a floor spent 24 re-plans (about 110 s) and still settled.

## Share rules

The kitchen is at most 20% of the floor and the bedrooms together at least 25%.
`zoning.estimated_tile_shares` gives the exact tile share of every room type from a macro plan (the same
boundary-ownership rules the solver applies; the estimate equals the finished floor to the last tile), so the
planner enforces the rules on plans, not on finished floors:

* `_balance_sizes` plans bedrooms as the smallest rectangles reaching `BEDROOM_TARGET_SHARE` (27%) in tiles
  (a room of h x w subgrids is (3h+1) x (3w+1) tiles), and caps the planned kitchen and living room;
* `_trim_corridor` lets bedrooms grow first while they are short of the target, and keeps the kitchen under its cap;
* plan selection takes plans meeting the shares first, then those with at most two suites per edge;
* the grid search counts a plan as good only if it meets the shares, so it picks grids where every floor can.

The validator checks them independently (`kitchen_share`, `bedroom_share` hard; `suites_per_edge` soft).

The living room must also keep a real size: `LIVING_MIN_SHARE` (12%) is a plan share problem, and the validator's
hard `living_minimum` rule is 10%. Without it a crowded floor with several balconies could squeeze the living room
to a few tiles and still pass every other rule. The accepted layouts the shares were checked against had bedrooms at
28-39% of the floor, bathrooms 7-15%, a kitchen 6-11%, living 18-30% and corridor 17-22%; crowded floors built here
land in the same ranges (bedrooms 30-38%, bathrooms 10-13%, kitchen 8-13%, corridor 17-23%). Planning crowded floors
with those proportions as explicit size targets was tried and lowered the share of clean plans, so they are results,
not targets.

Plan choice also prefers every bathroom on the building edge (plumbing), and edge suites put the bathroom on the
outer side; `bathrooms_on_edge` is a soft validator rule. On the ground floor `ensure_living_side_entrance` swaps
an entrance that touches the kitchen for a same-edged one touching the living room.

## Crowded buildings

The supported range is 1-3 floors, up to 8 bedrooms, 8 bathrooms (at most 2 per bedroom: a bathroom needs a
bedroom side), 2 kitchens and 3 balconies. Balconies only go on upper floors, so `distribute_rooms_across_floors`
moves bedroom-bathroom pairs to the lightest floor when the heaviest has `CROWDED_FLOOR_LOAD` (10) or more rooms and
is at least 3 heavier. Upper floors reuse the ground-floor stair, and some stair positions are infeasible for a
crowded floor, so `generate_multi_floor_building` generates the building again (up to 4 times, 6 when a floor has
`HEAVY_SEARCH_LOAD` (9) rooms or more, within `BUILDING_TIME_BUDGET`) when an upper floor finds no acceptable plan
or the finished building breaks a hard rule, and returns the best one. Retries of crowded floors search harder
(`zoning._STRICT_EFFORT`). Small floors keep the cheap search: a harder one cost 60 s per failed attempt on a
one-bedroom floor and could not succeed. The grid search widens its window when nothing in the usual one gets under
the corridor cap (a floor of 4 bedrooms, 4 bathrooms and 3 balconies needs about 15x15; one floor with 8 bedrooms,
8 bathrooms and 2 kitchens picks 13x19).

`diversity.py` defines the distance between two buildings (share of differing cells, best of the four mirror
images) and `LayoutHistory`. `service.generate_candidates(min_distance=..., known=...)` drops candidates too
close to a better-ranked one or to a known layout and generates further batches until enough remain.

## Grid search cost

The grid search is the slow part of a first request. It never considers a grid below
`GRID_CELLS_PER_MAIN_ROOM` (18) subgrids per bedroom, kitchen and living room, because small grids
have very few valid arrangements.
 It evaluates candidate grids in forked worker
processes, and forking is only safe from a single-threaded process. In a threaded host (Streamlit, an API
server) `choose_shared_grid` therefore runs `grid_search_cli.py` as a child process instead of searching
sequentially on one core. Results are cached in `data/grid_cache.json`; `data/grid_cache_prebuilt.json`
(built by `experiments/prebuild_grids.py`) covers the common requests so most never search at all.
Rebuild it whenever `zoning.GRID_CACHE_VERSION` changes.

The second entrance near the kitchen goes on a border corridor cell beside the kitchen. Carving it out of a
kitchen cell (the first implementation) left an L-shaped or missing kitchen and made every attempt fail.

## Determinism

`generate_multi_floor_building(seed=...)` seeds everything it uses, so the same
seed gives the same layout, independent of call order. Exceptions: the solver has
a per-attempt wall-clock cap, so a very loaded machine can change an outcome; and
`data/grid_cache.json` stores grid choices (delete it after changing the layout
rules, or bump `zoning.GRID_CACHE_VERSION`).

## Time limit and no repeats (`src/timed_generation.py`)

The app answers within 60 s, click to finished page, whatever the request. A pool of worker processes
(`WorkerPool`, spawned, so Streamlit's threads can use it; started with the app and warmed with the tile set) runs
several candidate seeds at once. `generate` takes the first candidate that passes every hard rule and is new, then
kills the workers still busy; at the deadline (45 to 50 s, less when many figures must be drawn: `generation_budget`
in `app.py`) busy workers are killed and replaced, so no solver can run past it. A request whose grid is not cached is
searched by one worker for at most 20 s. Figures are cached; the PDF, SVG and JSON are built when their button is
clicked.

Uniqueness: every returned layout is recorded in a `LayoutStore` (`~/.cache/nwfc-floorplan/layout_history.jsonl`,
override with `NWFC_HISTORY_FILE`, shared by all sessions). A new candidate is never identical to a recorded layout of
the same request (floors, counts, second entrance; mirror images count as identical). It is taken at once if it also
differs by at least 10% of the plan; if only less different layouts turn up, the most different is taken after 12 s.
If every attempt repeats, nothing is shown. A seed the user typed, or a share code, is reproduced as asked and is not
filtered. Measured: a small request admits few visibly different layouts (1 floor, 3 bed, 3 bath, 1 kitchen: 4 that
differ by 10%, 34 that differ at all, among 60 seeds), so a request used many times runs out of layouts that differ much;
widening that needs more variety in the generator (for example variable room sizes).
The API (`src/api.py`) has its own 55 s limit (`NWFC_API_TIME_LIMIT_SECONDS`) and the same guarantee. Its workers are a
`KillableExecutor` (`src/killable_pool.py`, spawned processes with a per-task deadline): a task still running at the
request's deadline is stopped by killing its worker, which is replaced, so a slow request cannot keep the pool busy
afterwards; waiting tasks are served round-robin per request, so one request that queues many tasks does not keep a
small one waiting behind all of them. If nothing finished by the limit the answer is 503; under heavy overload a
request is still answered within the limit (200 or 503), never later. Checked live by `experiments/api_live_check.py`.

## Extension points

* New layout rule: add a `Constraint` subclass in `constraints.py` (it is picked
  up by `validate_floorplan` automatically), then enforce it in the planner if
  the generator should satisfy it, not just report it.
* New tile set: any JSON in the format of `data/tileset_core.json`; N-WFC needs
  a *subcomplete* set (experiment D shows N-WFC failing on one that is not).
* New experiment: a function in `experiments/benchmarks.py` using the trial
  runners in `src/benchmark.py`.
