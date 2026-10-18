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

## Extension points

* New layout rule: add a `Constraint` subclass in `constraints.py` (it is picked
  up by `validate_floorplan` automatically), then enforce it in the planner if
  the generator should satisfy it, not just report it.
* New tile set: any JSON in the format of `data/tileset_core.json`; N-WFC needs
  a *subcomplete* set (experiment D shows N-WFC failing on one that is not).
* New experiment: a function in `experiments/benchmarks.py` using the trial
  runners in `src/benchmark.py`.
