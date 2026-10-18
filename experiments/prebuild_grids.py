"""Build data/grid_cache_prebuilt.json: the grid choice for every common request.

    python experiments/prebuild_grids.py            # builds what is missing (~45 min on 8 cores)
    python experiments/prebuild_grids.py --check    # lists what is missing, builds nothing

Covers 1-3 floors, 1-6 bedrooms, 1 to min(7, bedrooms + 2) bathrooms, one
kitchen, 0-2 balconies (2+ floors). Rebuild after any change that bumps
zoning.GRID_CACHE_VERSION: entries for other versions are ignored.
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import zoning  # noqa: E402
from multi_floor import distribute_rooms_across_floors  # noqa: E402
from tileset import Tileset  # noqa: E402


def requests():
    for floors in (1, 2, 3):
        for beds in range(1, 7):
            for baths in range(1, min(7, beds + 2) + 1):
                for balconies in ((0,) if floors == 1 else (0, 1, 2)):
                    counts = {"BED": beds, "BATH": baths, "KIT": 1, "LIV": 1}
                    if balconies:
                        counts["BALC"] = balconies
                    yield floors, counts


def floor_counts(floors, counts):
    per_floor = [dict(c, **({"STAIR": 1} if floors > 1 else {})) for c in distribute_rooms_across_floors(counts, floors)]
    return per_floor


def main():
    os.environ["NWFC_NO_PREBUILT"] = "1"
    zoning._GRID_CACHE_FILE = zoning._PREBUILT_GRID_FILE
    tileset = Tileset.load(os.path.join(ROOT, "data", "tileset_core.json"))
    todo = {}
    for floors, counts in requests():
        fc = floor_counts(floors, counts)
        key = zoning._grid_cache_key(fc)
        if key not in zoning._load_grid_cache():
            todo[key] = fc
    print(f"{len(todo)} requests to build", flush=True)
    if "--check" in sys.argv:
        return
    started = time.time()
    for i, fc in enumerate(todo.values(), 1):
        grid = zoning.choose_shared_grid(fc, compat=tileset.is_room_compatible)
        print(f"[{i}/{len(todo)}] {time.time() - started:6.0f}s  {grid}  {fc}", flush=True)


if __name__ == "__main__":
    main()
