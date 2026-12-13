"""Multi-floor building generation.

Generates 1-3 floors, each an independent N-WFC floor plan, connected by
a staircase kept at the exact same macro subgrid position on every floor
(a real stairwell is a fixed vertical shaft, not a different spot per
floor). Only the ground floor gets a building entrance; upper floors are
reached via the staircase instead, so their reachability is validated
from the staircase position rather than an entrance.

This is deliberately built as an orchestration layer on top of the
existing single-floor pipeline (solve_zoned_with_exact_counts,
wall_cleanup, entrance_cap, repair, ensure_entrance_on_border,
ensure_living_room_entrance_door) -- no per-floor generation logic is
duplicated here.
"""

import sys
import os
import logging
import random
import json
from typing import Dict, List, Optional, Tuple
import time as _time

sys.path.insert(0, os.path.dirname(__file__))

import zoning  # noqa: E402
from zoning import (  # noqa: E402
    PlanNotEligible,
    solve_zoned_with_exact_counts,
    count_actual_room_instances,
    ensure_entrance_on_border,
    ensure_living_side_entrance,
    choose_shared_grid,
)
from wall_cleanup import cleanup_cross_room_edges  # noqa: E402
from entrance_cap import cap_entrance_count  # noqa: E402
from repair import repair_connectivity, unify_corridor_network, enforce_internal_room_connectivity  # noqa: E402
from room_connections import enforce_room_connection_rules  # noqa: E402
from door_trim import trim_extra_doors  # noqa: E402
from validity import validate, check_reachability, check_structural_validity  # noqa: E402


def _strip_stray_entrances(tile_id_grid, tileset):
    """Convert any ENT cells to plain COR -- used on upper floors, which
    have no building entrance (they're reached via the staircase
    instead). Uses the same edge-preserving substitution as elsewhere so
    structural validity is never affected."""
    grid = [row[:] for row in tile_id_grid]
    rows, cols = len(grid), len(grid[0])
    for r in range(rows):
        for c in range(cols):
            if tileset.tiles[grid[r][c]].room_type != "ENT":
                continue
            current = tileset.tiles[grid[r][c]]
            for tid, t in tileset.tiles.items():
                if t.room_type == "COR" and all(
                    t.edge(d) == current.edge(d) for d in ("n", "s", "w", "e")
                ):
                    grid[r][c] = tid
                    break
    return grid


logger = logging.getLogger("nwfc.multi_floor")

class FloorResult:
    def __init__(self, floor_number, grid, is_ground_floor, structural_valid,
                 reachable, unreachable_cells, room_counts_actual, stair_positions):
        self.floor_number = floor_number
        self.grid = grid
        self.is_ground_floor = is_ground_floor
        self.structural_valid = structural_valid
        self.reachable = reachable
        self.unreachable_cells = unreachable_cells
        self.room_counts_actual = room_counts_actual
        self.stair_positions = stair_positions


def distribute_rooms_across_floors(room_counts, num_floors):
    """Split building-wide TOTAL room counts across floors.

    LIV is always exactly 1 per floor -- a fixed architectural
    requirement (every floor has its own living room), not part of the
    distributed pool. Any LIV value in room_counts is ignored for this
    purpose.

    BALC (balcony) is a special case: it's ONLY distributed among UPPER
    floors (floor 2 and above) -- a real ground floor has a verandah or
    patio at most, not an elevated balcony, so the ground floor never
    gets one regardless of how many were requested. If num_floors == 1
    (no upper floors exist at all), any requested balconies are simply
    not placed anywhere -- there's nowhere architecturally valid to put
    them.

    Other room types (BED, BATH, KIT, ...) are the TOTAL desired across
    the whole building, split as evenly as possible across ALL floors
    (extra remainder rooms go to the lower floors first).

    Returns a list of per-floor room_counts dicts, one per floor.
    """
    per_floor = [dict() for _ in range(num_floors)]
    for room_type, total in room_counts.items():
        if room_type in ("LIV", "BALC"):
            continue
        base = total // num_floors
        remainder = total % num_floors
        for i in range(num_floors):
            count = base + (1 if i < remainder else 0)
            if count > 0:
                per_floor[i][room_type] = count

    balc_total = room_counts.get("BALC", 0)
    num_upper_floors = num_floors - 1
    if balc_total > 0 and num_upper_floors > 0:
        base = balc_total // num_upper_floors
        remainder = balc_total % num_upper_floors
        for i in range(1, num_floors):  # floors index 1..N-1 are the upper floors
            upper_idx = i - 1
            count = base + (1 if upper_idx < remainder else 0)
            if count > 0:
                per_floor[i]["BALC"] = count

    _level_crowded_floors(per_floor)
    for i in range(num_floors):
        per_floor[i]["LIV"] = 1
    return per_floor


CROWDED_FLOOR_LOAD = 10   # bedrooms + bathrooms + kitchens + balconies on one floor
HEAVY_SEARCH_LOAD = 9     # floors this full get the harder plan search (and more building attempts) when retrying


def _load(counts):
    return sum(counts.get(t, 0) for t in ("BED", "BATH", "KIT", "BALC"))


def _level_crowded_floors(per_floor):
    """Balconies only go on upper floors, so an upper floor can end up with far more rooms than the
    ground floor (4 suites, a kitchen and 3 balconies against 4 suites and a kitchen). When the
    heaviest floor is crowded and at least 3 rooms heavier than the lightest, bedroom-bathroom pairs
    move from it to the lightest floor while that evens the load out. Lighter buildings are untouched."""
    while True:
        heavy = max(per_floor, key=_load)
        light = min(per_floor, key=_load)
        if _load(heavy) < CROWDED_FLOOR_LOAD or _load(heavy) - _load(light) < 3:
            return
        pair = [t for t in ("BED", "BATH") if heavy.get(t, 0) > 1]
        if len(pair) < 2 or abs(_load(heavy) - _load(light) - 2 * len(pair)) >= _load(heavy) - _load(light):
            return
        for t in pair:
            heavy[t] -= 1
            light[t] = light.get(t, 0) + 1


def _shared_grid_floor_counts(num_floors: int, room_counts: Dict[str, int]):
    per_floor_counts = distribute_rooms_across_floors(room_counts, num_floors)
    out = []
    for floor_counts in per_floor_counts:
        candidate_counts = dict(floor_counts)
        if num_floors > 1:
            candidate_counts["STAIR"] = 1
        out.append(candidate_counts)
    return out


def grid_is_cached(num_floors: int, room_counts: Dict[str, int]) -> bool:
    """True when the grid for this request is already known (memory or disk), so no search is needed."""
    key = zoning._grid_cache_key(_shared_grid_floor_counts(num_floors, room_counts))
    return key in zoning._GRID_CHOICE_CACHE or key in zoning._load_grid_cache()


def plan_shared_grid(tileset, num_floors: int, room_counts: Dict[str, int], time_budget: Optional[float] = None) -> Tuple[int, int]:
    """The (A, B) subgrid grid a building of these floors and room counts is
    generated on. The first call for a new request does a grid search
    (seconds); the result is cached in memory and in data/grid_cache.json, so
    call this once before fanning generation out to worker processes."""
    return choose_shared_grid(_shared_grid_floor_counts(num_floors, room_counts), compat=tileset.is_room_compatible,
                              time_budget=time_budget)


def _generate_building(tileset, num_floors: int, room_counts: Dict[str, int], C: int = 4,
                                   enforce_layer2: bool = True, context_scorer=None,
                                   max_attempts_per_floor: int = 30, seed: Optional[int] = None,
                                   second_entrance_near_kitchen: bool = False,
                                   total_time_budget: float = 6.0,
                                   verbose: bool = False, strict_upper: int = 0,
                                   deadline: Optional[float] = None,
                                   align_corridors: bool = True) -> List["FloorResult"]:
    """Generate `num_floors` (1-3) connected floor plans.

    deadline: wall-clock time (time.time()) by which the building should be done; each floor's search budget is
    capped to its share of what is left, but never below MIN_FLOOR_BUDGET so a floor can still finish.

    strict_upper: 0 = off; 1-3 = an upper floor that finds no acceptable plan with the ground floor's
    staircase raises zoning.PlanNotEligible instead of settling, searching harder at higher levels
    (see generate_multi_floor_building).

    align_corridors: upper floors prefer macro plans whose corridor lies over the floor below's. Off on the
    retries of generate_multi_floor_building, which need as much variety in plans as they can get.

    total_time_budget: a soft ceiling (seconds) on the WHOLE generation
    across all floors combined, not per floor -- each floor's own
    "quality search" (see solve_zoned_with_exact_counts) gets whatever
    time remains from this shared budget divided among the floors still
    left to generate, so an early floor that finishes quickly leaves
    more room for a harder later one, and floor budgets no longer simply
    stack on top of each other (which previously made a 2-floor building
    take up to 2x a single floor's own budget).

    second_entrance_near_kitchen: adds a service/back door near the
    kitchen on the GROUND FLOOR only -- upper floors have no building
    entrance at all (they're reached via the staircase), so a second
    entrance doesn't apply to them.

    room_counts: the BUILDING-WIDE TOTAL room request (e.g. "5 bedrooms"
    means 5 bedrooms total across every floor combined, not 5 on each
    floor) -- see distribute_rooms_across_floors. LIV is always exactly
    1 per floor regardless of what's passed here. STAIR is added
    automatically when num_floors > 1.

    Returns a list of FloorResult, one per floor, floor 1 first (ground).
    """
    if not (1 <= num_floors <= 3):
        raise ValueError("num_floors must be between 1 and 3")

    rng = random.Random(seed)
    # One mirror (rows, columns) for the whole building so staircases stay aligned.
    flip = (rng.random() < 0.5, rng.random() < 0.5)
    per_floor_counts = distribute_rooms_across_floors(room_counts, num_floors)

    # Grid size must accommodate whichever floor needs the most actual
    # space, not just whichever has the most room instances -- the
    # sizing algorithm's total space need for a floor depends heavily
    # on its specific room composition (e.g. a floor with just 1
    # bedroom but 2 balconies can need MORE total area than a floor
    # with 3 bedrooms and a kitchen, since balcony size derives from
    # living room size, which grows to absorb padding when there are
    # few bedrooms to distribute it across).
    #
    # Each dimension is maxed independently across floors, rather than
    # picking one floor's exact (A, B) pair -- picking a single floor's
    # pair verified to force a DIFFERENT floor into a grid shaped
    # nothing like its own composition (e.g. forced from its own
    # preferred 6x5 into an unrelated 6x6), which in turn caused a
    # severe slowdown for THAT floor (237s, worse than the original
    # problem this was meant to fix). Maxing each dimension keeps both
    # floors closer to a grid shaped like their own actual needs.
    A, B = plan_shared_grid(tileset, num_floors, room_counts)

    floors = []
    stair_positions = None
    bath_positions = None
    corridor_positions = None
    generation_start = _time.time()
    # Reserve a slice of the total budget for post-processing (repair,
    # cleanup, corridor unification, etc. after each floor's raw
    # generation) -- that overhead isn't captured by
    # solve_zoned_with_exact_counts's own internal budget, but still
    # counts against the "generate everything within N seconds" goal.
    overhead_reserve = min(2.0, total_time_budget * 0.2)

    for floor_number in range(1, num_floors + 1):
        is_ground = floor_number == 1
        floor_room_counts = dict(per_floor_counts[floor_number - 1])
        if num_floors > 1:
            floor_room_counts["STAIR"] = 1

        forced = {"STAIR": stair_positions} if (stair_positions and not is_ground) else None
        exterior_backtrack_budget = 110 if forced else 30
        floor_high_density = floor_room_counts.get("BED", 0) + floor_room_counts.get("BATH", 0) >= 8
        density_multiplier = 2 if floor_high_density else 1
        floor_max_attempts = max_attempts_per_floor * 3 * density_multiplier if forced else max_attempts_per_floor * density_multiplier

        floors_remaining = num_floors - floor_number + 1
        time_remaining = total_time_budget - overhead_reserve - (_time.time() - generation_start)
        # Never let a floor's budget drop below a reasonable floor
        # (5.0s, matching the per-attempt cap inside
        # solve_zoned_with_exact_counts) -- an earlier floor consuming
        # more than its "fair share" of the shared budget (verified to
        # happen routinely: a hard first-floor scenario, e.g. a second
        # entrance combined with a large kitchen, can easily take
        # 7-13s on its own) must never be allowed to starve a later
        # floor down to the point where EVERY one of its attempts gets
        # interrupted before completing, which was causing outright
        # generation failures ("last_grid never gets set") rather than
        # just running long. Preventing a hard failure takes priority
        # over strictly enforcing the nominal total time target.
        floor_time_budget = max(18.0 * density_multiplier, time_remaining / floors_remaining)
        if deadline is not None:
            floor_time_budget = min(floor_time_budget, max(MIN_FLOOR_BUDGET, (deadline - _time.time()) / floors_remaining))

        random.seed(rng.randint(0, 10_000_000))
        preferred = {"BATH": bath_positions} if (bath_positions and not is_ground) else None
        if corridor_positions and not is_ground and align_corridors:
            preferred = {**(preferred or {}), "CORRIDOR": corridor_positions}
        grid, plan, attempts, matched = solve_zoned_with_exact_counts(
            tileset, A=A, B=B, C=C, room_counts=floor_room_counts,
            enforce_layer2=enforce_layer2, context_scorer=context_scorer,
            max_attempts=floor_max_attempts, max_exterior_backtracks=exterior_backtrack_budget,
            forced_positions=forced, verbose=verbose,
            second_entrance_near_kitchen=(second_entrance_near_kitchen and is_ground),
            quality_search_time_budget=floor_time_budget, preferred_positions=preferred, flip=flip,
            strict=(int(strict_upper) if _load(floor_room_counts) >= HEAVY_SEARCH_LOAD else min(1, int(strict_upper))) if forced else 0,
        )
        logger.info("floor %d: %dx%d subgrids, %d attempt(s), counts %s", floor_number, A, B, attempts,
                    "matched" if matched else "NOT matched")
        if grid is None:
            raise RuntimeError(
                f"Failed to generate floor {floor_number} after {floor_max_attempts} attempts or {floor_time_budget:.0f}s."
            )

        grid, wall_fixes = cleanup_cross_room_edges(grid, tileset)
        # Guarantee every multi-subgrid room (KIT/BED/LIV/etc.) is
        # internally traversable throughout its own footprint -- nothing
        # in the core tile rules actually requires two physically
        # adjacent cells of the same room type to have an open
        # connection, so a wall between two of a room's own subgrids is
        # structurally valid but architecturally wrong, and can silently
        # split one requested room into disconnected same-type islands
        # that neither corridor-unification nor entrance-repair (both
        # built around reachability FROM the entrance, not a room's
        # connectivity to ITSELF) would ever catch.
        grid, _ = enforce_internal_room_connectivity(grid, tileset)

        if is_ground:
            max_ent = 2 if second_entrance_near_kitchen else 1
            diverse = ("LIV", "KIT") if second_entrance_near_kitchen else ()
            grid, _ = cap_entrance_count(grid, tileset, max_entrances=max_ent, preferred_types=("COR",),
                                          strict=True, prefer_diverse_adjacency=diverse)
            grid, _, _ = repair_connectivity(grid, tileset, prefer_corridor=True, protect_types=("KIT", "BALC"))
            grid, _ = ensure_entrance_on_border(grid, tileset)
            grid, _ = ensure_living_side_entrance(grid, tileset)
        else:
            # Upper floors: repair connectivity relative to the
            # staircase (their "entrance" from below) instead of ENT --
            # repair_connectivity supports this directly via
            # entrance_room_type, no change needed to that module.
            grid, _, _ = repair_connectivity(grid, tileset, entrance_room_type="STAIR", prefer_corridor=True, protect_types=("KIT", "BALC"))
            # An upper floor has no building entrance -- any ENT tile
            # that emerged (the CORRIDOR_ENTRANCE mechanism doesn't know
            # it's on a floor where that's meaningless) gets converted
            # back to a plain corridor cell.
            grid = _strip_stray_entrances(grid, tileset)

        # Every room gets exactly one connection to a corridor -- a real
        # door for BED/BATH/STAIR/ENT, an open archway (no door) for
        # KIT/LIV -- and no direct connections to any other room. Run
        # AFTER the connectivity repair above, then repair once more --
        # closing a room's extra connections can occasionally orphan
        # whatever was only reachable through them. In the rare case
        # where full connectivity genuinely requires a second connection,
        # this final repair pass prioritizes connectivity (a hard
        # requirement) over the single-connection rule (a softer
        # preference), rather than looping forever between the two.
        grid, room_connection_results = enforce_room_connection_rules(grid, tileset)
        entrance_type_for_repair = "ENT" if is_ground else "STAIR"
        grid, repairs, _ = repair_connectivity(grid, tileset, entrance_room_type=entrance_type_for_repair,
                                                prefer_corridor=True, protect_types=("KIT", "BALC"))
        # Ensure this floor's corridor network forms one continuous
        # spine, not fragmented islands -- largely already guaranteed at
        # the planning stage (zoning.py's is_corridor_macro_connected),
        # this is a final safety check/patch for any residual case.
        grid, corridor_unified = unify_corridor_network(grid, tileset)
        # Last: close the doors a room does not need (one doorway per room), keeping everything reachable.
        grid, _ = trim_extra_doors(grid, tileset)

        # Record this floor's actual staircase macro position(s) directly
        # from the plan dict (not by reverse-computing from raw cell
        # coordinates -- N-WFC subgrids OVERLAP by one shared row/column
        # with their neighbors, so a naive r//C, c//C conversion
        # incorrectly attributes shared boundary cells to multiple
        # adjacent macro positions).
        if num_floors > 1 and stair_positions is None:
            macro_positions = [pos for pos, rt in plan.items() if rt == "STAIR"]
            stair_positions = macro_positions if macro_positions else None
        if num_floors > 1 and corridor_positions is None:
            corridor_positions = [pos for pos, rt in plan.items() if rt == "CORRIDOR"] or None
        if num_floors > 1 and bath_positions is None:
            bath_macro_positions = [pos for pos, rt in plan.items() if rt == "BATH"]
            bath_positions = bath_macro_positions if bath_macro_positions else None

        rows, cols = len(grid), len(grid[0])
        stair_cells = [(r, c) for r in range(rows) for c in range(cols)
                       if tileset.tiles[grid[r][c]].room_type == "STAIR"]

        if is_ground:
            report = validate(grid, tileset)
            structural_valid = report.structural_valid
            reachable = report.functional_solvable
            unreachable = report.unreachable_cells
        else:
            structural_valid, _ = check_structural_validity(grid, tileset)
            all_reachable, unreachable, sealed, used = check_reachability(
                grid, tileset, entrance_cells=stair_cells if stair_cells else None
            )
            reachable = all_reachable

        actual_counts = count_actual_room_instances(grid, tileset)

        floors.append(FloorResult(
            floor_number=floor_number, grid=grid, is_ground_floor=is_ground,
            structural_valid=structural_valid, reachable=reachable,
            unreachable_cells=unreachable, room_counts_actual=actual_counts,
            stair_positions=stair_positions,
        ))

        if verbose:
            print(f"Floor {floor_number}: structural={structural_valid}, "
                  f"reachable={reachable}, rooms={actual_counts}")

    return floors


MAX_ROOM_COUNTS = {"BED": 8, "BATH": 8, "KIT": 2, "BALC": 3}   # the limits the app and the API enforce
MAX_LIVING_ROOMS_ONE_FLOOR = 4   # a one-floor building may have 1 to 4 living rooms; a multi-floor building has exactly 1 per floor


_UNSUPPORTED_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "unsupported_requests.json")
_UNSUPPORTED = None          # entries [floors, bed, bath, kitchen, balcony] (any number of living rooms)
_UNSUPPORTED_LIV = None      # entries [floors, bed, bath, kitchen, balcony, living rooms] (that number only)


def unsupported_reason(num_floors, room_counts):
    """Why a request is refused, or None. Beyond the numeric limits, some mixes broke a hard rule or did not finish
    in time: 50 (mostly 2 kitchens with few bedrooms) when checked on 23 Oct, and 42 more (few rooms spread over
    2-3 floors, a few very heavy mixes) when every supported request was run through the app's path twice on 12-13 Dec
    (data/unsupported_requests.json; floors, bed, bath, kitchen, balcony; experiments/full_space_sweep.py refuse)."""
    global _UNSUPPORTED, _UNSUPPORTED_LIV
    if _UNSUPPORTED is None:
        try:
            with open(_UNSUPPORTED_FILE) as f:
                rows = [tuple(r) for r in json.load(f)]
        except (OSError, ValueError):
            rows = []
        _UNSUPPORTED = {r for r in rows if len(r) == 5}
        _UNSUPPORTED_LIV = {r for r in rows if len(r) == 6}
    key = (num_floors, room_counts.get("BED", 0), room_counts.get("BATH", 0), room_counts.get("KIT", 0), room_counts.get("BALC", 0))
    if key in _UNSUPPORTED or key + (room_counts.get("LIV", 1),) in _UNSUPPORTED_LIV:
        return ("this room mix is not supported: it does not reliably produce a valid layout "
                "(try changing the number of floors, kitchens, bedrooms, bathrooms or balconies)")
    return None


def _check_supported(num_floors, room_counts):
    if not 1 <= num_floors <= 3:
        raise ValueError(f"num_floors must be 1-3, got {num_floors}")
    for room, limit in MAX_ROOM_COUNTS.items():
        if room_counts.get(room, 0) > limit:
            raise ValueError(f"at most {limit} of {room} are supported, got {room_counts[room]}")
    if room_counts.get("BED", 0) and room_counts.get("BATH", 0) > 2 * room_counts["BED"]:
        raise ValueError("a bathroom must sit against a bedroom: at most 2 bathrooms per bedroom")
    reason = unsupported_reason(num_floors, room_counts)
    if reason:
        raise ValueError(reason)


BUILDING_ATTEMPTS = 6   # tries at a building whose staircase every upper floor can live with and that breaks no hard rule
BUILDING_TIME_BUDGET = 45.0   # seconds: no new attempt starts after this, and a retry's floors are squeezed to fit (the best result so far is returned)
MIN_FLOOR_BUDGET = 5.0   # seconds: the least search time a floor gets, even when a retry is out of time


def generate_multi_floor_building(tileset, num_floors: int, room_counts: Dict[str, int], C: int = 4,
                                  seed: Optional[int] = None, **kwargs) -> List["FloorResult"]:
    """Generate `num_floors` (1-3) connected floor plans; see _generate_building for the options.

    Every upper floor must reuse the ground floor's staircase, and for some staircase positions a
    floor cannot meet the layout rules (a one-bedroom floor, for instance, cannot always keep its
    corridor under the cap). When an upper floor finds no acceptable plan, the whole building is
    generated again from the ground floor with a seed derived from `seed`, up to BUILDING_ATTEMPTS
    times (or until BUILDING_TIME_BUDGET is used up); a building that breaks a hard rule is also generated
    again, and the one with the fewest broken rules is returned. The last attempt takes the best plan it can get, as before. The first attempt uses
    `seed` itself, so a building that works first time is the same as ever.

    Raises ValueError for a request beyond the supported limits (MAX_ROOM_COUNTS, 1-3 floors, at most
    2 bathrooms per bedroom): those have no prebuilt grid and could spend many minutes searching."""
    _check_supported(num_floors, room_counts)
    seeds = random.Random(seed)
    best = None
    started = _time.time()
    heavy = any(_load(c) >= HEAVY_SEARCH_LOAD for c in distribute_rooms_across_floors(room_counts, num_floors))
    attempts = BUILDING_ATTEMPTS if heavy else 4
    for attempt in range(attempts):
        out_of_time = _time.time() - started > BUILDING_TIME_BUDGET
        if best is not None and out_of_time:
            break
        last = attempt == attempts - 1 or num_floors == 1 or out_of_time
        try:
            floors = _generate_building(tileset, num_floors, room_counts, C, seed=seed if attempt == 0 else seeds.randint(0, 10_000_000),
                                        strict_upper=0 if last else (1 if attempt == 0 else 3),
                                        deadline=None if attempt == 0 else started + BUILDING_TIME_BUDGET,
                                        align_corridors=(attempt == 0), **kwargs)
        except PlanNotEligible as exc:
            logger.info("building attempt %d: %s; choosing another staircase", attempt + 1, exc)
            continue
        problems = _hard_violations(tileset, floors, room_counts)
        if best is None or problems < best[0]:
            best = (problems, floors)
        if not problems:
            break
        logger.info("building attempt %d broke %d hard rule(s); generating it again", attempt + 1, problems)
    if best is None:
        raise RuntimeError("unreachable")
    return best[1]


def _hard_violations(tileset, floors, room_counts) -> int:
    """How many hard layout rules the finished building breaks (checked independently of the generator)."""
    from constraints import validate_building
    from floorplan import FloorPlan
    report = validate_building([FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors], room_counts)
    return sum(len(f.hard_violations) for f in report.floors) + len([v for v in report.building_violations if v.severity.value == "hard"])
