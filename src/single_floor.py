"""The single-floor generate-and-repair pipeline (zoned planning, wall cleanup, entrance cap, connectivity
repair, door trimming, validation), as one call.

It lives here, not in app.py, so the worker processes of ``timed_generation`` can run it. The code is the app's
original inline pipeline, moved unchanged: a given seed gives the same plan as before (share codes rely on that).
No Streamlit here.
"""

import random
import time

from zoning import (
    solve_zoned_with_exact_counts,
    count_actual_room_instances,
    ensure_entrance_on_border,
    ensure_living_side_entrance,
)
from nwfc import solve_nwfc
from validity import validate
from repair import repair_connectivity, unify_corridor_network, enforce_internal_room_connectivity
from entrance_cap import cap_entrance_count
from room_connections import enforce_room_connection_rules
from door_trim import trim_extra_doors
from wall_cleanup import cleanup_cross_room_edges


def generate_single_floor(seed, zoning_enabled, room_counts, A, B, C, enforce_layer2,
                            scorer, use_scorer, second_entrance_near_kitchen, auto_repair, tileset):
    """The full single-floor generate-and-repair pipeline, as one call
    so it can be run more than once (for auto-retry) without duplicating
    this sequence. Returns a dict of every value the report/render code
    needs -- deliberately a dict, not a dataclass, so this stays a
    faithful extraction of what was previously inline code rather than
    a new abstraction with its own behavior to verify.
    """
    random.seed(seed)
    t0 = time.perf_counter()
    exterior_backtracks = None
    zoning_attempts = None
    zoning_matched = None

    if zoning_enabled:
        grid, subgrid_plan, zoning_attempts, zoning_matched = solve_zoned_with_exact_counts(
            tileset, A=A, B=B, C=C, room_counts=room_counts,
            enforce_layer2=enforce_layer2, context_scorer=scorer if use_scorer else None,
            second_entrance_near_kitchen=second_entrance_near_kitchen,
        )
        if grid is None:
            return None
    else:
        try:
            result = solve_nwfc(
                tileset, A=A, B=B, C=C,
                enforce_layer2=enforce_layer2,
                context_scorer=scorer if use_scorer else None,
                max_exterior_backtracks=50,
            )
        except RuntimeError:
            return None
        grid = result.global_grid
        exterior_backtracks = result.exterior_backtracks

    gen_time = time.perf_counter() - t0

    grid, wall_fixes = cleanup_cross_room_edges(grid, tileset)

    if zoning_enabled:
        grid, _ = enforce_internal_room_connectivity(grid, tileset)

    if zoning_enabled:
        max_ent = 2 if second_entrance_near_kitchen else 1
        diverse = ("LIV", "KIT") if second_entrance_near_kitchen else ()
        grid, entrance_conversions = cap_entrance_count(
            grid, tileset, max_entrances=max_ent, preferred_types=("COR",), strict=True,
            prefer_diverse_adjacency=diverse,
        )
    else:
        grid, entrance_conversions = cap_entrance_count(grid, tileset)

    repairs_made = []
    room_connection_results = None
    corridor_unified = None
    if auto_repair:
        grid, repairs_made, _ = repair_connectivity(grid, tileset, prefer_corridor=True, protect_types=("KIT", "BALC"))
        if zoning_enabled:
            grid, room_connection_results = enforce_room_connection_rules(grid, tileset)
            grid, extra_repairs, _ = repair_connectivity(grid, tileset, prefer_corridor=True, protect_types=("KIT", "BALC"))
            repairs_made += extra_repairs
            grid, corridor_unified = unify_corridor_network(grid, tileset)
    if zoning_enabled:
        grid, _ = ensure_entrance_on_border(grid, tileset)
        grid, _ = ensure_living_side_entrance(grid, tileset)
        if auto_repair:
            grid, _ = trim_extra_doors(grid, tileset)   # one doorway per room, as in the multi-floor path

    report = validate(grid, tileset)
    actual_counts = count_actual_room_instances(grid, tileset) if zoning_enabled else None

    return {
        "grid": grid, "gen_time": gen_time, "exterior_backtracks": exterior_backtracks,
        "zoning_attempts": zoning_attempts, "zoning_matched": zoning_matched, "wall_fixes": wall_fixes,
        "entrance_conversions": entrance_conversions, "repairs_made": repairs_made,
        "room_connection_results": room_connection_results, "corridor_unified": corridor_unified,
        "report": report, "actual_counts": actual_counts, "seed": seed,
    }


def score_quality(result, second_entrance_near_kitchen, has_balcony, tileset):
    """A simple count of how many of the "soft" (best-effort, not
    hard-guaranteed) architectural preferences a generated result
    satisfies -- used to pick the best of several auto-retry attempts.
    Hard requirements (structural validity, reachability, exact counts)
    are assumed already satisfied before this is called; this only
    differentiates among otherwise-valid results."""
    score, max_score = 0, 0
    if result["corridor_unified"] is not None:
        max_score += 1
        score += int(bool(result["corridor_unified"]))
    if second_entrance_near_kitchen and result["room_connection_results"]:
        max_score += 1
        ent_results = [r for r in result["room_connection_results"] if r["room_type"] == "ENT"]
        score += int(any(r["connected_to"] == "KIT" for r in ent_results))
    if has_balcony:
        max_score += 1
        rows, cols = len(result["grid"]), len(result["grid"][0])
        balc_cells = [(r, c) for r in range(rows) for c in range(cols)
                      if tileset.tiles[result["grid"][r][c]].room_type == "BALC"]
        on_border = balc_cells and all(
            r == 0 or r == rows - 1 or c == 0 or c == cols - 1 for (r, c) in balc_cells
        )
        score += int(bool(on_border))
    return score, max_score
