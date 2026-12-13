# N-WFC Floor-Plan Generator

Generates **schematic** multi-floor floor plans with **Nested Wave Function
Collapse** (N-WFC; Nie, Zheng, Zhuang, Togelius, *IEEE Trans. Games* 16(4), 2024),
extended with a macro-level room planner so that room counts and layout rules
can be controlled. Output is a concept layout only. It is **not** building-code
compliant and makes no claim to be.

What is in the box:

* the generator (baseline WFC, N-WFC, macro planner, repair, multi-floor);
* an **independent validator** (`floorplan.py`, `constraints.py`) that re-checks every layout rule on the finished plan and scores it;
* **parallel ranked generation** (`service.py`) and a **REST API + container** (`api.py`, `Dockerfile`);
* a **benchmark suite** with a written report ([docs/BENCHMARKS.md](docs/BENCHMARKS.md));
* **generation traces and GIFs** of how WFC and N-WFC work, including contradictions;
* a Streamlit UI (`app.py`).

## Quick start

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements-dev.txt -r requirements-api.txt

streamlit run app.py                         # interactive UI (tick "Control exact room counts"); restart it after code changes
                                             # five colour themes (3 dark, 2 light) in the sidebar "Theme" box
                                             # the plan stays when a widget changes; share code, SVG/JSON export, compare view
python experiments/reproducibility_table.py  # regenerate the seed table of every report/paper building figure
                                             # generation always finishes within 60 s (parallel workers, hard deadline); random layouts are never repeated
uvicorn api:app --app-dir src --port 8000    # REST API
python experiments/api_live_check.py http://localhost:8000      # live check of the running API (17 checks)
python experiments/e2e_browser_check.py http://localhost:8765  # real-browser check of the running app (17 checks; needs Playwright)
python experiments/full_space_sweep.py summary                  # time and rule results over the whole supported space
python -m pytest -m "not slow" -q            # fast tests (324 passed, ~7 min on 12 Dec; the full suite adds the slow ones)
python -m pytest -q                          # everything (~3 min more)
```

```python
import sys; sys.path.insert(0, "src")
from tileset import Tileset
from multi_floor import generate_multi_floor_building
from floorplan import FloorPlan
from constraints import validate_building
from visualize import render_floor_plan

tileset = Tileset.load("data/tileset_core.json")
request = {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2}   # building-wide totals
floors = generate_multi_floor_building(tileset, num_floors=2, room_counts=request, seed=7)

report = validate_building([FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors], request)
print(report.summary())          # valid or not, every violation, quality score /100
render_floor_plan(floors[0].grid, tileset).savefig("floor1.png")
```

**Best of N, in parallel.** `service.generate_best(tileset, request, num_floors=2, n_candidates=8, top_k=3)`
generates N seeds on all cores, validates each, and returns them best first.

**REST API.**

```bash
curl -X POST 127.0.0.1:8000/generate -H 'content-type: application/json' \
  -d '{"rooms": {"bedroom": 3, "bathroom": 2}, "floors": 1, "candidates": 4, "render": true}'
```

Returns the best candidates with their seeds, rule results, quality score and per-floor room grids
(plus base64 PNGs if asked). `GET /health` for liveness.

**Distinct layouts.** Returned layouts differ from each other by at least `min_distance` (default 0.10: a tenth
of the plan's cells have another room type, mirror images counting as the same layout). Unless `avoid_repeats`
is false, they also differ from every layout the server already returned for the same rooms and floors, so
repeating a request gives new layouts. In Python: `service.generate_candidates(..., min_distance=0.1, known=...)`;
the distance is `diversity.layout_distance`. A request that admits few different layouts may return fewer than
asked.

**Container.** `docker build -t nwfc-floorplan . && docker run --rm -p 8000:8000 nwfc-floorplan`
(309 MB, non-root). Built and run with Podman here; deployment to a cloud service is not covered
and not tested. Grid choices for every request in the range (1-3 floors, 1-8 bedrooms, 1-8 bathrooms with at most 2 per bedroom,
1-2 kitchens, 0-3 balconies; 936 requests) ship in `data/grid_cache_prebuilt.json`, so their first request needs no search. 844 of them are *supported*
(checked end to end, see [results/FULL_SPACE.md](results/FULL_SPACE.md)); 92 mixes (`data/unsupported_requests.json`) are refused
because they broke a hard rule or did not finish in time (50 found on 23 Oct, 42 more by the whole-space sweep on 13 Dec), and the app offers the nearest supported mix instead; any other
request does a one-off search (about 10 s with 8 cores in the cases timed) and caches it in
`data/grid_cache.json`; mount `data/` as a volume to keep it.

The same seed always gives the same layout (`tests/test_reproducibility.py`), with one caveat: the
tile solver has a wall-clock cap per attempt, so a heavily loaded machine can cut an attempt short.

## How it works

Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). In short:

1. **Tileset** (`data/tileset_core.json`, 1968 tiles): four edge types per tile, a room type and a
   weight; a door-compatibility matrix says which room types may connect.
2. **Grid choice** (`zoning.choose_shared_grid`): one grid for all floors, the smallest on which every
   floor reliably gets plans that meet the layout rules with the corridor under its cap. Deterministic,
   evaluated in parallel, cached.
3. **Macro planner** (`zoning.py`, `dense_placement.py`): gives every subgrid a room type. Many candidate
   plans are generated, repaired, scored against the layout rules, and spare corridor is handed back to rooms.
4. **N-WFC** (`nwfc.py`, `wfc_core.py`): fills each subgrid with tiles restricted to the planned room
   type, in diagonal order, with shared boundary rows/columns and exterior backtracking.
   `wfc_core.solve` is the standard WFC baseline.
5. **Repair and validation** (`wall_cleanup.py`, `repair.py`, `room_connections.py`, `validity.py`).
6. **Multi-floor** (`multi_floor.py`): splits rooms across floors; the staircase stays in the same place.

### Layout rules

Enforced by the generator and re-checked independently by `constraints.py` on every layout:

- Exact requested room counts; bedrooms, bathrooms, the kitchen and the living room are solid rectangles.
- The living room is on the building edge and never touches a bedroom, the kitchen or a balcony.
- One connected corridor, at most 24% of the floor.
- Staircases touch corridor only, on every floor, in the same place.
- Every bathroom is flush against a full side of a bedroom; all bathrooms on a floor are the same size.
- Bathrooms touch only bedrooms, other bathrooms and corridor; the kitchen touches no bedroom, bathroom or living room.
- The kitchen is at most 20% of the floor; the bedrooms together are at least 25% (the planner aims at 27%); the living room is at least 10%.
- Every bedroom's long side is 1.25 to 1.5 times its short side, measured on the finished tiles. A bedroom of h x w
  planner cells is (3h+1) x (3w+1) tiles, one row or column fewer on each side a bathroom shares a wall with it, so the
  planner only uses bedroom shapes that come out right (2x3, 4x3, 3x5, 5x4 cells and so on) and predicts the finished
  size exactly.
- On the ground floor the entrance door touches the living room where the tiles allow it (a final swap moves it off the kitchen side; in 38 of 40 test builds it succeeded and it never made a layout worse).
- Balconies touch the exterior wall; placement keeps them off bathrooms, the kitchen and the staircase.
- Every room is reachable, none is isolated.

Soft rules are scored, not enforced: bathrooms on the building edge (easier plumbing; the planner prefers such plans and puts suite bathrooms on the outer side, but it is not guaranteed), at most two bedroom-bathroom suites along any one building edge (the
generator prefers plans that meet it; requests with more bathrooms than bedrooms cannot always), one doorway per
room (`src/door_trim.py` trims extra doorways as the last pipeline step; the validator scores it), room proportions, kitchen/living balance.

### Measured behaviour

Latest check (my own validation runs, not yet in the benchmark report): 9 room mixes (1 to 3 floors, up to 7
bathrooms), 24 seeds each, with the second entrance on for half of them. All 216 buildings passed every hard
rule, including the kitchen (at most 18% in those runs) and bedroom (25% or more) shares; mean generation
time was 1 to 4 s per building, the slowest 4.7 s. A later run, after the bedroom-ratio rule (9 mixes, 16 seeds):
all 144 buildings valid and all 528 bedrooms between 1.25 and 1.50. Warm generation took 1 to 8 s on average per
mix; the slowest single building took 23 s (a 6-bedroom, 3-floor request that needed staircase retries), so a
15 s ceiling is not guaranteed for the largest multi-floor requests. The experiments in [docs/BENCHMARKS.md](docs/BENCHMARKS.md)
(tables and the version comparison) were re-run on 12-13 Dec 2026 on the current code (30 to 60 trials per configuration). The headline results there:

- The shipped code passed the full rule check in 0% of buildings; the current code passes in 100% on every
  benchmark request (seven pipeline requests, 30 buildings each). Over the whole supported request space
  (844 requests, one click each through the app's path, 50 s engine budget, two full passes with different seeds) every request
  returned a layout that passes every hard rule within the budget (mean 8 s, slowest 43.5 s); see [results/FULL_SPACE.md](results/FULL_SPACE.md).
- On this tileset N-WFC is slower than baseline WFC with edge matching only (1.44x at 7x7 falling to 1.03x at 46x46)
  and faster with Layer 2 on from 10x10 up (0.91x down to 0.82x); its clearest advantage is constant memory.
- On a tileset that is not subcomplete, N-WFC fails every time and the recorded contradictions show why.
- Layout diversity is limited by the rules, and is worked on in three ways. Suites (bedrooms with flush
  bathrooms) are placed against the building edges, at most two per edge, in varied positions; the grid search
  never picks a grid smaller than 18 subgrids per bedroom, kitchen and living room, so there is room to arrange
  them; and the distinctness filter above rejects near-duplicates. In a 20-seed check the share of layout pairs
  closer than 10% of the plan (up to mirroring) for whole buildings was 6%, 8% and 20% for 2, 3 and 4-bedroom
  single-floor requests and 30% for a 3-bedroom two-floor one (it was 24, 64, 66 and 48% before). For the ground
  floor of a 5-bedroom, 5-bathroom, 2-floor request, 30 seeds gave about 8 different arrangements: that floor
  holds a staircase, kitchen, living room and three suites under all the rules, and has few valid layouts.
  The Streamlit app keeps what it has shown and retries another seed (Random seed mode) rather than repeat a layout.
## Configuration, logging, traces

```python
from config import GenerationConfig, apply_config, setup_logging
cfg = GenerationConfig.load("configs/default.json"); cfg.corridor_accept_share = 0.20; apply_config(cfg)
setup_logging("INFO")                     # grid choices, fail-soft warnings
```

`python experiments/make_animation.py` renders GIFs of baseline WFC, N-WFC and an N-WFC run with
contradictions and recovery into `docs/media/`; `generation_trace.py` produces the frames.

## Known limitations

- Only the 844 supported requests are guaranteed (a rule-passing, never-repeated layout within the 60 s limit). The app also
  accepts requests outside the cache (no bedroom, bathroom or kitchen, or several living rooms); those are time-bounded only:
  in an 80-request sample 38 returned a rule-passing layout and 26 returned nothing before the deadline (`results/FULL_SPACE.md`).
- Future work and ideas (variable room sizes, one thin corridor network, more floors, windows, ...) are listed, not implemented, in
  [docs/FUTURE_WORK.md](docs/FUTURE_WORK.md).
- A request outside the prebuilt grid choices pays a one-off grid search (about 10 s on 8 cores, cached
  afterwards); with fewer cores it takes proportionally longer.
- Windows, furniture and building-code rules are out of scope (no window tiles exist).
- Pure Python: large requests are slow compared with compiled implementations.

## Data

`data/resplan/` contains the ResPlan dataset's metadata, license (CC BY 4.0) and split file. The 300 MB
`ResPlan.pkl` is not in the repository; see `data/resplan/README.md`. It is only needed to retrain the
optional selection heuristic.

## Documents

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the pipeline, the representations, who checks what.
- [docs/BENCHMARKS.md](docs/BENCHMARKS.md): experiments A to E and the version comparison.
- [docs/FUTURE_WORK.md](docs/FUTURE_WORK.md): ideas and future work, referenced and not implemented.
- [docs/PHASES.md](docs/PHASES.md): Phase 1 (October reports, frozen) and Phase 2 (everything since November: `phase2/paper/`, `phase2/report/`, the benchmarks and sweeps).
- `PROJECT_HANDOVER.md`: the earlier state-of-the-project notes (partly superseded).
- `experiments/e1`-`e5`: the original benchmark scripts, superseded by `experiments/benchmarks.py`;
  their saved results in `data/generated/` predate the macro planner.
