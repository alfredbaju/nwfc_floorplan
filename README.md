# N-WFC Floor-Plan Generator

Generates **schematic** multi-floor floor plans with **Nested Wave Function
Collapse** (N-WFC; Nie, Zheng, Zhuang, Togelius, *IEEE Trans. Games* 16(4), 2024),
extended with a macro-level room planner so that room counts and layout rules
can be controlled. Output is a concept layout only. It is **not** building-code
compliant and makes no claim to be.

## Quick start

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements-dev.txt

streamlit run app.py                    # interactive UI (tick "Control exact room counts")
python -m pytest -m "not slow" -q       # fast tests (~10 s)
python -m pytest -q                     # everything (~4 min, generation-heavy)
```

```python
import sys; sys.path.insert(0, "src")
from tileset import Tileset
from multi_floor import generate_multi_floor_building
from visualize import render_floor_plan

tileset = Tileset.load("data/tileset_core.json")
floors = generate_multi_floor_building(
    tileset, num_floors=2, seed=7,
    room_counts={"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2},  # building-wide totals
)
for floor in floors:
    render_floor_plan(floor.grid, tileset, title=f"Floor {floor.floor_number}").savefig(f"floor{floor.floor_number}.png")
```

The same seed always gives the same layout (tested in `tests/test_reproducibility.py`),
with one caveat: the tile solver has a wall-clock cap per attempt, so a heavily
loaded machine can cut an attempt short and change the outcome.

## How it works

1. **Tileset** (`data/tileset_core.json`, 1968 tiles): each tile has four edge
   types, a room type and a weight. A door-compatibility matrix decides which
   room types may connect.
2. **Grid choice** (`zoning.choose_shared_grid`): one grid for all floors,
   the smallest on which every floor reliably gets plans that meet the layout
   rules with the corridor under its cap. Results are cached in
   `data/grid_cache.json`.
3. **Macro planner** (`zoning.py`, `dense_placement.py`): assigns every
   subgrid a room type. Many candidate plans are generated, repaired
   (rectangular living room, pocket merging), scored against the layout rules,
   and spare corridor is handed back to rooms (`_trim_corridor`).
4. **N-WFC** (`nwfc.py`, `wfc_core.py`): fills each subgrid with tiles,
   restricted to the planned room type, in diagonal order, with shared
   boundary rows/columns and exterior backtracking. `wfc_core.solve` is the
   standard WFC baseline.
5. **Repair and validation** (`wall_cleanup.py`, `repair.py`, `room_connections.py`,
   `validity.py`): wall cleanup, connectivity, entrance placement, reachability.
6. **Multi-floor** (`multi_floor.py`): splits rooms across floors; the
   staircase keeps the same position on every floor.

### Layout rules the generator enforces

- Exact requested room counts; bedrooms, bathrooms, the kitchen, the living room
  and balconies are solid rectangles.
- The living room is a rectangle on the building edge and never touches a
  bedroom, the kitchen or a balcony.
- One connected corridor; the corridor stays at or under about 24% of the floor.
- Staircases touch corridor only (on every floor).
- Every bathroom is flush against a full side of a bedroom, and all bathrooms
  on a floor are the same size.
- The kitchen never touches a bedroom, bathroom or the living room.
- Bathrooms touch only bedrooms, other bathrooms or corridor.
- Balconies touch the exterior wall; placement keeps them off bathrooms, the
  kitchen and the staircase.

### Measured behaviour (current code)

8 room mixes (1 to 3 floors, 1 to 7 bathrooms), 12 seeds each, 168 floors:
0 generation failures, 0 wrong room counts, every rule above holds on every
floor, 158 of 168 floors at or under 24% corridor (mean 15 to 21% per mix,
worst 26.5%). Typical generation time is 1 to 10 s; the first request for a
new room mix also pays a one-off grid search (up to about 15 s), cached after that.

## Known limitations

- Very dense requests (for example 6 bedrooms and 7 bathrooms) can end slightly
  over the corridor cap.
- Windows, furniture and building-code rules are out of scope (no window tiles exist).
- `tests/test_new_features.py` has two stale tests (kitchen share and balcony
  area ratio) that fail on the shipped code too; the rules they encode were
  replaced and they await a decision on the intended rule.
- Generation is pure Python: large requests are slow compared with compiled implementations.

## Data

`data/resplan/` contains the ResPlan dataset's metadata, license (CC BY 4.0) and
split file. The 300 MB `ResPlan.pkl` is not in the repository; see
`data/resplan/README.md` for where to get it. It is only needed to retrain the
optional selection heuristic.

## Project documents

- `PROJECT_HANDOVER.md`: detailed state of the project, written for a fresh contributor.
- `experiments/`: benchmark scripts (time vs size, backtracking rate, solvability,
  case studies, ablation). Their saved results in `data/generated/` predate the
  macro planner and should be regenerated before being cited.
