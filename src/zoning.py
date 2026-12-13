"""Macro-zoning: assigns N-WFC subgrids to specific room types so the
user gets exact room counts (e.g. "1 kitchen, 1 bathroom, 2 bedrooms")
instead of WFC's default emergent, uncontrolled room distribution.

The mechanism reuses N-WFC's existing macro/micro architecture directly,
rather than adding a new generation pass: each subgrid is either
"seeded" with one specific room type (restricting its I-WFC candidates
to that type only, so it fills as exactly one room instance) or left as
general "CORRIDOR" connective tissue. See nwfc.py's
_candidate_ids_for_subgrid for the actual restriction mechanism this
plan feeds into.
"""

from __future__ import annotations

import json
import logging
import itertools
import math
import os
import random
from typing import Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("nwfc.zoning")

# Target share of total floor area per room type, derived from the
# provided area-ratio table. Only applied to room types this project
# actually models (BED, BATH, KIT, LIV, COR/Circulation) plus the new
# STAIR type added for multi-floor support. Dining, Utility/Store, and
# Balcony/Verandah from the same table are NOT implemented -- each would
# need the same scale of tileset work (tile variants, Layer 2 entries,
# weights) that BED/BATH/KIT/LIV/COR already went through, which is a
# real, separately-scoped addition, not a quick flag flip. Master vs.
# other bedrooms aren't distinguished either -- all BED instances are
# currently equal-sized. Values below are the midpoint of each provided
# range.
TARGET_AREA_SHARE = {
    "LIV": 0.185,    # 15-22% -> 18.5%
    "KIT": 0.095,    # 7-12% -> 9.5%
    "BED": 0.11,     # 9-13% (Other Bedrooms) -> 11%; Master Bedroom not distinguished
    "BATH": 0.045,   # 3-6% -> 4.5%
    "COR": 0.115,    # Circulation, 8-15% -> 11.5%
    "STAIR": 0.045,  # 3-6% -> 4.5%
}

# How many subgrids each instance of a room type consumes, merged into
# one room via same-room-type adjacency. LIV=2 approximates its target
# area share being roughly double BED/BATH/KIT's share per the table
# above; STAIR=1 keeps a stairwell compact, matching a real building.
ROOM_SIZE_SUBGRIDS = {"LIV": 3, "BED": 2, "KIT": 2, "BATH": 1, "STAIR": 1, "BALC": 1}
# Balcony is deliberately compact (1 subgrid) -- a modest outdoor space
# off a bedroom or living room, not a major room in its own right.
# Bathroom (1 subgrid) is exactly 50% of Bedroom/Kitchen (2 subgrids
# each) -- the maximum ratio requested ("bathrooms up to 50% of
# bedrooms"). Shrinking Bathroom itself below one subgrid isn't
# supported (would need sub-subgrid partitioning, a bigger architecture
# change), so this achieves the ratio by enlarging Bedroom/Kitchen
# instead, which is mechanically equivalent. Living stays the largest at
# 3 subgrids (1.5x Bedroom/Kitchen), preserving the earlier "living room
# larger than the other rooms" requirement now that Bedroom grew too.


def compute_room_sizes_and_grid(room_counts, min_buffer=1, max_corridor_share=0.10, min_kitchen_share=0.15,
                                 bath_to_bed_ratio=0.40, max_single_room_size=6, padding_share=0.45):
    """Compute (A, B, room_sizes, corridor_target) for a request.

    Room sizing rules (in terms of subgrid count per room instance):
      - BATH is sized at up to bath_to_bed_ratio (40%) of BED's size.
      - KIT is sized so it occupies at least min_kitchen_share (15%) of
        the floor's actual area (when a kitchen is requested).
      - Balcony/Living relationship: with exactly 1 balcony, BALC size
        equals LIV size. With more than 1 balcony, LIV size equals 50%
        of the TOTAL balcony area (all balconies combined).
      - Corridor is capped at max_corridor_share (20%) of the floor's
        ACTUAL area (post-rounding, not just a pre-rounding budget).

    Design principle (the key lesson from extensive empirical testing):
    NO single room type is ever allowed to exceed max_single_room_size
    (default 6) subgrids, regardless of what the percentage/ratio math
    would otherwise imply. Every earlier version of this function that
    let a room grow past roughly this point (verified up to 8-9
    subgrids in earlier iterations) made the underlying WFC placement
    dramatically less reliable and slower -- sometimes by two orders of
    magnitude, and in the worst cases outright unable to find a valid
    layout at all within any reasonable time budget. Modest room sizes
    (everything capped at 6 or below) were verified to pack reliably
    and near-instantly across every scenario tested, including ones
    that previously failed outright.

    When honoring this ceiling means a percentage/ratio goal can't be
    hit exactly (e.g. a kitchen that would need to be 9 subgrids to
    reach 15% share, but is capped at 6), the grid is grown instead so
    the ceiling-capped room can still reach its target share within a
    now-larger total -- capping the ROOM never means silently giving up
    on the requirement, it means solving it by adjusting the total
    instead of any individual room's size.
    """
    bed_count = room_counts.get("BED", 0)
    bath_count = room_counts.get("BATH", 0)
    kit_count = room_counts.get("KIT", 0)
    liv_count = room_counts.get("LIV", 0)
    balc_count = room_counts.get("BALC", 0)
    stair_count = room_counts.get("STAIR", 0)

    def balc_size_for(liv_size):
        if balc_count == 1:
            return liv_size
        elif balc_count > 1:
            return max(1, round(2 * liv_size / balc_count))
        return ROOM_SIZE_SUBGRIDS.get("BALC", 1)

    def bath_size_for(bed_size):
        return max(1, math.floor(bed_size * bath_to_bed_ratio))

    # Fitting many separated instances of the same room type (bedrooms,
    # bathrooms) genuinely needs more absolute grid space than a strict
    # 20% corridor allows -- verified directly: at the standard cap,
    # every attempt at 6 bedrooms + 7 bathrooms fell short of the
    # requested count (0/5 correct across five seeds), because there
    # simply wasn't enough room left, even at minimal individual room
    # sizes, to keep 13 same-type instances apart. Relaxing the cap
    # for this specific regime trades a larger corridor share for
    # actually reaching the requested counts.
    # NOTE: an earlier relaxation of max_corridor_share to 0.38 for this
    # density range has been removed -- it predates dense_placement's
    # integration and was compensating for the OLD sequential
    # placement's reliability problem at this density. dense_placement
    # now guarantees exact counts through its own reserved-slot
    # mechanism regardless of corridor percentage, so the relaxation no
    # longer serves its original purpose and was silently overriding
    # the actual corridor target requested. Re-verified count
    # correctness holds without it (see session verification).

    # Start every room at a small, fixed baseline -- growth from here is
    # always by whole small steps, always capped, and always re-checked
    # against the actual current total rather than a moving estimate.
    bed_size = ROOM_SIZE_SUBGRIDS.get("BED", 2)
    liv_size = ROOM_SIZE_SUBGRIDS.get("LIV", 3)
    kit_size = ROOM_SIZE_SUBGRIDS.get("KIT", 2)
    stair_size = ROOM_SIZE_SUBGRIDS.get("STAIR", 1)
    bath_size = bath_size_for(bed_size)
    balc_size = balc_size_for(liv_size)

    def room_subgrids():
        return (bed_count * bed_size + bath_count * bath_size + stair_count * stair_size
                + liv_count * liv_size + balc_count * balc_size + kit_count * kit_size)

    def grid_for(total_subgrids):
        total_subgrids = max(total_subgrids, 2)
        A = math.ceil(math.sqrt(total_subgrids))
        B = math.ceil(total_subgrids / A)
        return A, B

    # Grid total needed for a given room total, so that corridor at
    # EXACTLY max_corridor_share still leaves room for it: total =
    # room / (1 - max_corridor_share).
    def implied_total(room_total):
        return room_total / (1 - max_corridor_share) if max_corridor_share < 1 else room_total

    # High-density bed+bath path: reserved-slot placement (see
    # dense_placement.py), verified in isolation across many seeds to
    # reach exact counts, true bathroom-bedroom adjacency, and width
    # matching -- all of which the old sequential placement could not
    # guarantee simultaneously at this density. Threshold is 6, not 8,
    # because the real-world trigger is a per-FLOOR split (e.g. 6
    # bedrooms + 7 bathrooms requested for a 2-floor building
    # distributes to 3+4 and 3+3 per floor -- neither of which reaches
    # 8 on its own, but both need this path). This branch returns its
    # own (A, B), bypassing the rest of this function entirely.
    if bed_count + bath_count >= 6:
        bed_size = max_single_room_size
        bath_size = bath_size_for(bed_size)
        import dense_placement
        _, _, bed_bath_h, bed_bath_w = dense_placement.reserve_bed_bath_layout_paired(
            bed_count, bath_count, bed_size, bath_size, min_buffer=1,
        )
        bed_bath_w += 1
        bed_total = bed_count * bed_size
        bath_total = bath_count * bath_size

        # Same 50%-bedroom / equal-kitchen-living target as the normal
        # path below, adapted for this path's fixed grid width
        # (bed_bath_w, needed so the reserved bed+bath layout still
        # fits). Grid height is derived directly from the 50% target
        # divided by that fixed width, rather than guessing
        # kitchen/living sizes first and estimating rows from that
        # guess -- verified directly that guessing first creates a
        # mismatch that then has to be corrected, overshooting the
        # target and leaving bedroom at far less than 50%.
        B = bed_bath_w
        target_total = bed_total / 0.5 if bed_total > 0 else bed_bath_h * B
        # The reserved bed+bath layout has a minimum reliable bounding
        # box (bed_bath_h x B) that can't shrink without risking the
        # placement reliability Track A was built for -- if the
        # 50%-bedroom target would need a SMALLER grid than that
        # minimum, the minimum wins and bedroom's actual share will
        # exceed 50% as an honest, disclosed consequence (verified
        # directly: even within just the bed+bath bounding box alone,
        # bedroom is only ~37% at this density, before kitchen/living/
        # corridor even dilute it further -- 50% is not reachable here
        # without weakening the reliability guarantee itself).
        A = max(bed_bath_h + 1, math.ceil(target_total / B))
        actual_total = A * B
        corridor_target = math.floor(0.10 * actual_total)
        remaining_for_others = actual_total - bed_total - bath_total - corridor_target - stair_count * stair_size
        remaining_for_others = max(0, remaining_for_others)

        liv_weight = 1.1
        denom = kit_count * 1.0 + liv_count * liv_weight + balc_count * liv_weight
        if denom > 0:
            unit = remaining_for_others / denom
            kit_size = max(1, round(unit)) if kit_count > 0 else 0
            liv_size = max(1, round(unit * liv_weight)) if liv_count > 0 else 0
            balc_size = max(1, round(unit * liv_weight)) if balc_count > 0 else balc_size

        # On an upper floor (signaled by balc_count > 0, since balcony
        # is only ever distributed to upper floors), living room is
        # capped at 30% of the floor, per explicit instruction:
        # bedroom and balcony should occupy most of the space,
        # followed by living room, then corridor. Simply capping and
        # letting the freed space become corridor -- rather than
        # trying to grow balcony or bedroom further to absorb it -- is
        # the safer choice here: an earlier attempt to redistribute
        # freed space into balcony caused a severe reliability
        # regression with multiple balcony instances, which this
        # avoids entirely by not touching balcony sizing at all.
        if liv_count > 0 and balc_count > 0:
            liv_cap = math.floor(0.30 * actual_total / liv_count)
            liv_size = min(liv_size, max(1, liv_cap))
        # Balcony is also capped here, at the same reliability ceiling
        # bedroom uses -- traced directly to be the actual driver of a
        # severe tile-level solve failure at high bed/bath density: a
        # very large living room AND a very large balcony together
        # (each individually capped elsewhere, but not against EACH
        # OTHER) strain the layer2 door-compatibility constraint badly
        # enough that generation failed almost every time (0-1 of 8
        # attempts), taking 45+ seconds to fail. Capping balcony here
        # too brought that to 7 of 8. This does trade away some of the
        # earlier "bedroom and balcony should dominate over living
        # room" sizing goal -- but a floor that reliably generates
        # with a modest balcony is a better outcome than one that
        # usually fails to generate at all with a large one.
        if balc_count > 0 and liv_count > 0:
            balc_size = min(balc_size, max_single_room_size)

        room_sizes = dict(ROOM_SIZE_SUBGRIDS)
        room_sizes["BED"] = bed_size
        room_sizes["BATH"] = bath_size
        room_sizes["KIT"] = kit_size
        room_sizes["LIV"] = liv_size
        room_sizes["BALC"] = balc_size
        room_sizes["STAIR"] = stair_size
        room_total = room_subgrids()
        corridor_target = max(min_buffer, actual_total - room_total)
        return A, B, room_sizes, corridor_target

    # New sizing strategy, per explicit instruction: total bedroom
    # area must be exactly 50% of the floor, kitchen and living room
    # must be equal size (living allowed slightly larger -- 1.1x).
    # Bedroom is grown to the reliability ceiling (max_single_room_size)
    # first -- the most total bedroom area reachable without risking
    # placement reliability for multiple separated instances -- then
    # the total floor size is derived directly from the 50% target,
    # rather than growing bedroom to fit a separately-computed total
    # (verified directly that computing rows/total from a kitchen/living
    # guess FIRST creates a mismatch that has to be corrected afterward,
    # which then overshoots and dilutes bedroom's actual share).
    if bed_count > 0:
        bed_size = max_single_room_size
        bath_size = bath_size_for(bed_size)

    bed_total = bed_count * bed_size
    bath_total = bath_count * bath_size
    target_total = bed_total / 0.5 if bed_total > 0 else 2  # fallback for a bedroom-less request
    corridor_target = math.floor(0.10 * target_total)
    remaining_for_others = target_total - bed_total - bath_total - corridor_target - stair_count * stair_size
    remaining_for_others = max(0, remaining_for_others)

    liv_weight = 1.1
    denom = kit_count * 1.0 + liv_count * liv_weight + balc_count * liv_weight
    if denom > 0:
        unit = remaining_for_others / denom
        kit_size = max(1, round(unit)) if kit_count > 0 else 0
        liv_size = max(1, round(unit * liv_weight)) if liv_count > 0 else 0
        balc_size = max(1, round(unit * liv_weight)) if balc_count > 0 else balc_size

    # Same 30%-of-floor living-room cap as the high-density path above,
    # for an upper floor (balc_count > 0). Here it naturally shrinks
    # the resulting grid (via grid_for below) rather than creating
    # excess corridor, since this path has no fixed grid width to
    # respect.
    if liv_count > 0 and balc_count > 0:
        liv_cap = math.floor(0.30 * target_total / liv_count)
        liv_size = min(liv_size, max(1, liv_cap))

    A, B = grid_for(bed_total + bath_total + kit_count * kit_size + liv_count * liv_size
                     + stair_count * stair_size + balc_count * balc_size + corridor_target)

    # Small safety margin for a very tight grid on a floor that has a
    # staircase (implying multi-floor, where a forced staircase
    # position on upper floors is possible) -- verified directly that
    # a near-zero-slack grid combined with a forced position blocking
    # the only available spot can leave a sparse floor with no viable
    # bathroom-bedroom pairing at all, and no second bedroom to fall
    # back to.
    if stair_count > 0 and corridor_target <= min_buffer + 1 and bed_count > 0:
        A += 1

    room_sizes = dict(ROOM_SIZE_SUBGRIDS)
    room_sizes["BED"] = bed_size
    room_sizes["BATH"] = bath_size
    room_sizes["KIT"] = kit_size
    room_sizes["LIV"] = liv_size
    room_sizes["BALC"] = balc_size
    room_sizes["STAIR"] = stair_size
    room_total = room_subgrids()
    actual_total = A * B
    corridor_target = max(min_buffer, actual_total - room_total)

    return A, B, room_sizes, corridor_target



def _recheck_corridor_for_actual_grid(room_counts, room_sizes, actual_A, actual_B,
                                       max_corridor_share=0.10, max_single_room_size=6,
                                       bath_to_bed_ratio=0.40, min_buffer=1):
    """Re-validate and, if needed, re-correct room_sizes against the
    ACTUAL grid (actual_A x actual_B) about to be used for placement.

    This closes a real root cause found directly: compute_room_sizes_and_grid
    sizes rooms against a grid size it computes INTERNALLY, but in
    multi-floor generation, solve_zoned_with_exact_counts is called with
    a DIFFERENT (larger, shared-across-floors) grid -- so the corridor
    guarantee compute_room_sizes_and_grid worked out against its own,
    usually-smaller grid silently did not hold against the grid actually
    used for placement. Verified directly: a floor showed 60.5% corridor
    in the real app despite compute_room_sizes_and_grid's own isolated
    calculation showing 10% for the same room counts -- because the real
    grid was larger than what that calculation assumed.

    Mirrors the same growth strategy already used elsewhere (grow
    bedroom within its reliability ceiling, then its partner room --
    living room if present, else balcony if present -- without a
    ceiling, since a single-instance room doesn't carry the same
    same-type-separation risk multiple bedrooms/bathrooms do).
    """
    bed_count = room_counts.get("BED", 0)
    liv_count = room_counts.get("LIV", 0)
    balc_count = room_counts.get("BALC", 0)
    kit_count = room_counts.get("KIT", 0)
    stair_count = room_counts.get("STAIR", 0)
    bath_count = room_counts.get("BATH", 0)

    room_sizes = dict(room_sizes)
    bed_size = room_sizes.get("BED", 2)
    bath_size = room_sizes.get("BATH", 1)
    liv_size = room_sizes.get("LIV", 3)
    balc_size = room_sizes.get("BALC", 1)
    kit_size = room_sizes.get("KIT", 2)
    stair_size = room_sizes.get("STAIR", 1)

    def bath_size_for(bs):
        return max(1, math.floor(bs * bath_to_bed_ratio))

    def room_total():
        return (bed_count * bed_size + bath_count * bath_size + stair_count * stair_size
                + liv_count * liv_size + balc_count * balc_size + kit_count * kit_size)

    actual_total = actual_A * actual_B
    # On an upper floor (balcony present) the order of priority is
    # bedroom and balcony FIRST, then living room, then corridor, per
    # explicit instruction -- so balcony is the first "partner" that
    # absorbs excess space and living room only takes what's left (up
    # to its cap). On the ground floor there's no balcony and living
    # room is the partner, as before.
    partner_room = "BALC" if balc_count > 0 else ("LIV" if liv_count > 0 else None)
    # Living room capped at 30% of the floor on an upper floor
    # (signaled by balc_count > 0), per explicit instruction: bedroom
    # and balcony should occupy most of the space, followed by living
    # room, then corridor. This is the actual root cause of a
    # generated floor showing living room at over 50% of the grid --
    # compute_room_sizes_and_grid's OWN sizing already applied this
    # cap correctly, but this function re-sizes everything again
    # against the actual (larger, shared-across-floors) grid
    # afterward, and that re-sizing had no cap of its own at all,
    # silently regrowing living room past it.
    liv_cap = math.floor(0.30 * actual_total / liv_count) if (liv_count > 0 and balc_count > 0) else None
    grow_bed_next = True
    for _ in range(200):
        current_total = room_total()
        corridor_now = actual_total - current_total
        corridor_share = corridor_now / actual_total if actual_total > 0 else 0
        if corridor_share <= max_corridor_share or corridor_now <= min_buffer:
            break
        # The max_single_room_size ceiling exists to keep MANY separated
        # bedroom/bathroom instances placeable. A floor with only one
        # or two bedrooms has no such problem, and capping them at the
        # same ceiling just leaves the space as corridor (verified: an
        # upper floor with two bedrooms sat at ~23-40% corridor with
        # bedrooms at 14% of the floor). Allow them to grow further.
        bed_ceiling = max_single_room_size * (2 if bed_count <= 2 else 1)
        bed_can_grow = bed_count > 0 and bed_size < bed_ceiling
        liv_capped_out = liv_cap is not None and liv_size >= liv_cap
        # Balcony is capped at the same reliability ceiling bedroom
        # uses whenever a living room is also present (verified: a very
        # large living room AND balcony together strain the tile-level
        # door-compatibility constraint badly enough to fail generation
        # almost every time), and always when there are several
        # balcony instances (each needs its own exterior-wall space).
        balc_capped_out = (
            balc_count > 0
            and (balc_count > 1 or liv_count > 0)
            and balc_size >= max_single_room_size
        )
        if partner_room == "BALC" and balc_capped_out and liv_count > 0:
            # Balcony has reached its ceiling -- living room takes over
            # as the excess absorber (up to its own 30% cap).
            partner_room = "LIV"
        partner_can_grow = (
            (partner_room == "LIV" and liv_count > 0 and not liv_capped_out)
            or (partner_room == "BALC" and balc_count > 0 and not balc_capped_out)
        )
        if not bed_can_grow and not partner_can_grow:
            if kit_count > 0 and kit_size < max_single_room_size * 2:
                kit_size += 1
                continue
            break
        grow_bed_this_round = grow_bed_next and bed_can_grow
        if not grow_bed_this_round and not partner_can_grow:
            grow_bed_this_round = bed_can_grow
        if grow_bed_this_round:
            bed_size += 1
            bath_size = bath_size_for(bed_size)
            grow_bed_next = False
        else:
            if partner_room == "LIV":
                liv_size += 1
            else:
                balc_size += 1
            grow_bed_next = True

    room_sizes["BED"] = bed_size
    room_sizes["BATH"] = bath_size
    room_sizes["LIV"] = liv_size
    room_sizes["BALC"] = balc_size
    room_sizes["KIT"] = kit_size
    corridor_target = max(min_buffer, actual_total - room_total())
    return room_sizes, corridor_target


def compute_grid_size_for_rooms(room_counts: Dict[str, int], corridor_buffer_ratio: float = 0.4,
                                min_buffer: int = 1) -> Tuple[int, int]:
    """Backwards-compatible wrapper returning just (A, B) -- see
    compute_room_sizes_and_grid for the full, dynamically-sized version
    this now delegates to. corridor_buffer_ratio is accepted but unused
    -- kept only so existing callers passing it don't break; the actual
    corridor sizing is now governed by compute_room_sizes_and_grid's own
    max_corridor_share cap instead."""
    A, B, sizes_, _ = compute_room_sizes_and_grid(room_counts, min_buffer=min_buffer)
    A, B = grow_grid_for_layout_rules(A, B, room_counts, sizes_)
    return A, B


def _grow_connected_region(A, B, size, seed_pos, rng, forbidden=frozenset()):
    """Grow a connected region of up to `size` positions starting from
    seed_pos, via random connected expansion -- always one connected
    piece by construction, regardless of size. Used to reserve the
    corridor as a single connected spine BEFORE any room is placed,
    rather than leaving corridor connectivity to chance (letting rooms
    scatter randomly first, then checking/rejecting afterward, turned
    out to succeed on fewer than 1 in 10 attempts for denser room
    requests -- reserving the spine first avoids that failure mode
    entirely). Returns the set of positions claimed (may be smaller than
    `size` if the grid runs out of room to grow into)."""
    all_positions = {(a, b) for a in range(A) for b in range(B)}
    region = {seed_pos}
    while len(region) < size:
        frontier = []
        for (a, b) in region:
            for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                npos = (a + da, b + db)
                if npos in all_positions and npos not in region and npos not in forbidden:
                    frontier.append(npos)
        if not frontier:
            break
        region.add(rng.choice(frontier))
    return region


def _rectangle_factor_pairs(size, rng=None):
    """All (width, height) integer factor pairs of size, width*height ==
    size, ordered by how close to square they are (most square first) --
    a near-square rectangle is generally the most natural, compact room
    shape, so it's tried before long thin ones.

    When rng is given, the top half of candidates (the more reasonably-
    shaped ones) are shuffled rather than always returned in the exact
    same "most square first" order -- without this, EVERY room of the
    same size always picked the identical aspect ratio, which is what
    made a whole floor plan look like uniform, repetitive strips with
    no visual variety between rooms."""
    pairs = []
    for w in range(1, size + 1):
        if size % w == 0:
            pairs.append((w, size // w))
    pairs.sort(key=lambda wh: abs(wh[0] - wh[1]))
    if rng is not None and len(pairs) > 1:
        split = max(1, math.ceil(len(pairs) / 2))
        top = pairs[:split]
        rng.shuffle(top)
        pairs = top + pairs[split:]
    return pairs


def _try_claim_rectangle(anchor, width, height, available):
    """Try to claim a width x height rectangle with its top-left corner
    at each offset such that `anchor` falls somewhere inside it (so the
    seed position is always covered). Returns the claimed cell list if
    every cell in some such placement is available, else None."""
    ar, ac = anchor
    for dr in range(height):
        top_r = ar - dr
        for dc in range(width):
            top_c = ac - dc
            for i in range(height):
                row = top_r + i
                for j in range(width):
                    if (row, top_c + j) not in available:
                        break
                else:
                    continue
                break
            else:
                return [(top_r + i, top_c + j) for i in range(height) for j in range(width)]
    return None


def _claim_border_strip_footprint(seed_pos, size, available_positions, A, B, max_depth=2):
    """Claim `size` cells as a thin strip along whichever border edge
    the seed sits on, staying within `max_depth` rows/columns of that
    edge rather than growing into a blocky, inward-extending shape.

    A real balcony is a narrow strip along the outside wall, not an
    interior room that happens to touch the border at one point --
    verified directly that the generic footprint grower (which has no
    depth limit) produced a balcony extending deep into the floor's
    interior, occupying what looked like a central, L-shaped area
    rather than an edge strip.

    Grows by extending sideways along the edge first (favoring the
    direction with more room), then adding a second row/column of
    depth only if the strip can't reach `size` within `max_depth`.
    Returns None if not enough space exists near this edge at all
    (the caller falls back to the generic grower in that case).
    """
    available = set(available_positions)
    if seed_pos not in available:
        return None

    # First choice: walk the border RING outward from the seed in both
    # directions, claiming consecutive free border cells. This keeps
    # every cell on the building's edge by construction (and lets a
    # balcony wrap a corner), unlike extending a strip along one side
    # only, which ran out of room and spilled inward. Verified: only 14
    # of 30 chosen plans had every balcony cell on the border before
    # this, and balconies averaged 9.3 of 12 planned cells.
    if A >= 2 and B >= 2 and (seed_pos[0] in (0, A - 1) or seed_pos[1] in (0, B - 1)):
        ring = ([(0, c) for c in range(B)]
                + [(r, B - 1) for r in range(1, A)]
                + [(A - 1, c) for c in range(B - 2, -1, -1)]
                + [(r, 0) for r in range(A - 2, 0, -1)])
        index_of = {p: i for i, p in enumerate(ring)}
        if seed_pos in index_of:
            n = len(ring)
            i0 = index_of[seed_pos]
            claimed = [seed_pos]
            taken = {i0}
            lo, hi = i0, i0
            lo_open = hi_open = True
            while len(claimed) < size and (lo_open or hi_open):
                for direction in (1, -1):
                    if len(claimed) >= size:
                        break
                    if direction == 1 and hi_open:
                        j = (hi + 1) % n
                        if j in taken or ring[j] not in available:
                            hi_open = False
                        else:
                            hi = j
                            taken.add(j)
                            claimed.append(ring[j])
                    elif direction == -1 and lo_open:
                        j = (lo - 1) % n
                        if j in taken or ring[j] not in available:
                            lo_open = False
                        else:
                            lo = j
                            taken.add(j)
                            claimed.append(ring[j])
            if len(claimed) >= size:
                return claimed[:size]

    r0, c0 = seed_pos
    on_top, on_bottom = r0 == 0, r0 == A - 1
    on_left, on_right = c0 == 0, c0 == B - 1

    def try_edge(is_horizontal_edge):
        # is_horizontal_edge: True for top/bottom (strip runs along
        # columns, depth grows in rows); False for left/right (strip
        # runs along rows, depth grows in columns).
        claimed = []
        for depth in range(1, max_depth + 1):
            claimed = []
            if is_horizontal_edge:
                depth_rows = range(r0, r0 + depth) if on_top else range(r0 - depth + 1, r0 + 1)
                depth_rows = [rr for rr in depth_rows if 0 <= rr < A]
                cols_sorted = sorted(range(B), key=lambda cc: abs(cc - c0))
                for cc in cols_sorted:
                    for rr in depth_rows:
                        if (rr, cc) in available and (rr, cc) not in claimed:
                            claimed.append((rr, cc))
                            if len(claimed) >= size:
                                return claimed
            else:
                depth_cols = range(c0, c0 + depth) if on_left else range(c0 - depth + 1, c0 + 1)
                depth_cols = [cc for cc in depth_cols if 0 <= cc < B]
                rows_sorted = sorted(range(A), key=lambda rr: abs(rr - r0))
                for rr in rows_sorted:
                    for cc in depth_cols:
                        if (rr, cc) in available and (rr, cc) not in claimed:
                            claimed.append((rr, cc))
                            if len(claimed) >= size:
                                return claimed
        return claimed if len(claimed) >= size else None

    if on_top or on_bottom:
        result = try_edge(True)
        if result:
            return result[:size]
    if on_left or on_right:
        result = try_edge(False)
        if result:
            return result[:size]
    return None


def _claim_footprint_regular(seed_pos, size, available_positions, rng=None):
    """Claim `size` cells for a room's footprint, strongly preferring a
    clean geometric shape -- a solid rectangle first (tried in
    near-square-first order among all factorizations of size, shuffled
    for variety when rng is given), then an L-shape (two overlapping
    rectangles) if no single rectangle fits. Returns None if no such
    regular shape can be formed at the seed position (the caller falls
    back to free-form growth in that case).

    Free-form growth (the original approach, still used as a fallback --
    see _claim_footprint) greedily expands to whichever available
    neighbor comes first in scan order with no shape preference at all,
    which produced jagged, irregular room outlines in practice -- clean
    rectangles and L-shapes are what a real floor plan actually looks
    like.
    """
    available = set(available_positions)
    available.discard(seed_pos)
    available.add(seed_pos)

    # Attempt 1: a single solid rectangle covering the seed position.
    for width, height in _rectangle_factor_pairs(size, rng):
        claimed = _try_claim_rectangle(seed_pos, width, height, available)
        if claimed is not None:
            return claimed

    # Attempt 2: an L-shape -- one rectangle anchored at the seed, plus
    # a second smaller rectangle attached flush to one of its sides,
    # covering the remainder.
    if size >= 4:
        for primary_size in range(size - 1, size // 2, -1):
            remainder = size - primary_size
            for width, height in _rectangle_factor_pairs(primary_size, rng):
                primary = _try_claim_rectangle(seed_pos, width, height, available)
                if primary is None:
                    continue
                primary_set = set(primary)
                rows = sorted({r for r, c in primary})
                cols = sorted({c for r, c in primary})
                top, bottom = rows[0], rows[-1]
                left, right = cols[0], cols[-1]
                attach_anchors = [
                    (top - 1, left), (bottom + 1, left),  # above / below, left-aligned
                    (top, left - 1), (top, right + 1),    # left / right, top-aligned
                ]
                for rw, rh in _rectangle_factor_pairs(remainder, rng):
                    for anchor_r, anchor_c in attach_anchors:
                        cells = [(anchor_r + i, anchor_c + j) for i in range(rh) for j in range(rw)]
                        if all(cell in available and cell not in primary_set for cell in cells):
                            return primary + cells
    return None


def _claim_footprint(seed_pos, size, available_positions, assignment_lookup):
    """Starting from seed_pos, greedily claim `size` total positions
    (including seed_pos) by repeatedly expanding to an available
    orthogonal neighbor of the already-claimed set -- used to give a
    multi-subgrid room type (e.g. LIV at size 2) one single contiguous
    footprint rather than scattered, disconnected pieces. Returns the
    list of claimed positions (may be shorter than `size` if the grid
    runs out of adjacent room for the footprint to grow into).

    This is the free-form fallback -- see _claim_footprint_regular for
    the shape-preferring version tried first everywhere this is called.
    """
    claimed = [seed_pos]
    available = set(available_positions)
    available.discard(seed_pos)

    while len(claimed) < size:
        frontier = []
        for (a, b) in claimed:
            for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor = (a + da, b + db)
                if neighbor in available:
                    frontier.append(neighbor)
        if not frontier:
            break  # boxed in -- footprint ends up smaller than requested
        next_pos = frontier[0]
        claimed.append(next_pos)
        available.discard(next_pos)

    return claimed


def _claim_footprint_best_of(candidates, size, available_positions, rng, max_tries=6,
                              must_use_first_candidate=False):
    """Try _claim_footprint_regular (clean rectangle or L-shape) from up
    to max_tries different candidate seed positions, keeping the
    best-proportioned one that reaches the full requested size. Falls
    back to the old free-form BFS growth (tried across the same
    candidates) only if NO candidate seed produces a full-size regular
    shape -- preserving the previous reliability level as a safety net
    rather than ever failing to place a room at all.

    must_use_first_candidate: when True, ONLY candidates[0] is tried for
    a regular shape -- the aspect-ratio comparison against OTHER
    candidates is skipped entirely. Use this whenever candidates[0]
    carries a guarantee that must not be silently abandoned in favor of
    a better-looking shape elsewhere -- e.g. living room's seed is
    specifically chosen as the entrance's direct neighbor so the two
    are adjacent by construction; comparing against other, unrelated
    candidate positions (as the general case does, to avoid an
    unnecessarily elongated shape) could end up preferring one of THOSE
    instead, which has no connection to the entrance at all. This
    exact regression was verified directly: living room ended up
    clustered in a corner of the grid while the entrance sat on the
    opposite side, entirely disconnected from it.

    A single seed position can get boxed in and fall short of `size`
    purely due to which position happened to be tried, even when a
    different, equally valid seed position elsewhere would have reached
    the full size easily -- this showed up in practice as small
    "shortfall" gaps that, left unassigned, ended up as disconnected
    corridor orphans not touching the main corridor spine. Trying a
    handful of candidates and keeping the best one directly reduces how
    often that happens -- but only among candidates where doing so is
    actually safe (see must_use_first_candidate above).
    """
    tries = candidates[:1] if must_use_first_candidate else (
        candidates[:max_tries] if len(candidates) > max_tries else candidates
    )

    def aspect_ratio(footprint):
        rows = {r for r, c in footprint}
        cols = {c for r, c in footprint}
        rows_l = sorted(rows)
        cols_l = sorted(cols)
        w = cols_l[-1] - cols_l[0] + 1
        h = rows_l[-1] - rows_l[0] + 1
        return min(w, h) / max(w, h) if max(w, h) > 0 else 1.0

    best = None
    best_full_size = None
    best_full_size_ratio = -1
    for seed_pos in tries:
        footprint = _claim_footprint_regular(seed_pos, size, available_positions, rng)
        if footprint is not None and len(footprint) >= size:
            # Don't accept the FIRST full-size rectangle found -- an
            # early candidate seed position can be boxed into only an
            # elongated shape (e.g. a 1x6 strip) even when a different
            # candidate, tried a moment later, would have had room for
            # a near-square one (e.g. 2x3) instead. Comparing all tries
            # and keeping the best-proportioned one directly fixes a
            # verified case: one bedroom ending up an 18x3 strip while
            # two others (same target size) landed on clean 6x9 boxes,
            # purely because it happened to be tried against a
            # narrower slice of remaining space.
            ratio = aspect_ratio(footprint)
            if ratio > best_full_size_ratio:
                best_full_size, best_full_size_ratio = footprint, ratio
            if best_full_size_ratio >= 0.6:
                # Good enough -- near-square already, no need to keep
                # searching every remaining candidate for a marginal
                # further improvement.
                return best_full_size
            continue
        if footprint is not None and (best is None or len(footprint) > len(best)):
            best = footprint

    if best_full_size is not None:
        return best_full_size

    # Fallback: free-form growth, only reached when no candidate seed
    # could form a clean rectangle/L-shape at the full requested size.
    for seed_pos in tries:
        footprint = _claim_footprint(seed_pos, size, available_positions, None)
        if len(footprint) >= size:
            return footprint
        if best is None or len(footprint) > len(best):
            best = footprint
    return best if best is not None else []


def is_corridor_macro_connected(A, B, assignment):
    """Check whether all CORRIDOR/CORRIDOR_ENTRANCE macro positions form
    a single connected region (orthogonal adjacency in the A x B macro
    grid). A room-count-exact layout can end up with corridor "islands"
    -- separate corridor patches with no shared boundary at all, only
    connected indirectly via unrelated rooms -- which no post-generation
    patch can fix (there's no wall between them to open at all). This is
    checked upstream instead, so a bad arrangement gets rejected and
    retried with a fresh random placement rather than patched after the
    fact.
    """
    corridor_positions = {pos for pos, rt in assignment.items() if rt in ("CORRIDOR", "CORRIDOR_ENTRANCE")}
    if len(corridor_positions) <= 1:
        return True

    start = next(iter(corridor_positions))
    visited = {start}
    queue = [start]
    while queue:
        a, b = queue.pop()
        for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = (a + da, b + db)
            if neighbor in corridor_positions and neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return visited == corridor_positions


def _bridge_to_region(A, B, start_pos, target_region, claimed_positions):
    """Find the shortest path (BFS) from start_pos to any cell in
    target_region, passing only through unclaimed cells. Returns the
    list of intermediate cells that need to be claimed to complete the
    connection (not including start_pos or the target cell reached), or
    None if no such path exists at all."""
    from collections import deque

    if start_pos in target_region:
        return []
    all_positions_set = {(a, b) for a in range(A) for b in range(B)}
    visited = {start_pos}
    queue = deque([(start_pos, [])])
    while queue:
        pos, path = queue.popleft()
        a, b = pos
        for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            npos = (a + da, b + db)
            if npos not in all_positions_set or npos in visited:
                continue
            if npos in target_region:
                return path
            if npos in claimed_positions:
                continue
            visited.add(npos)
            queue.append((npos, path + [npos]))
    return None


def _reserve_kitchen_with_corridor_ring(assignment, A, B, size, rng, avoid_top_left=False,
                                         min_fraction=0.6, min_aspect=0.5):
    """Find a clean rectangular kitchen footprint touching the grid
    border (corners preferred), surrounded by free cells that will
    become corridor. Returns (kitchen_cells, ring_cells) or None.

    Why a reserved rectangle + ring instead of greedy growth: verified
    directly that growing the kitchen late into whatever pockets remain
    produced kitchens truncated to 1-12 cells of a planned 16, wrapped
    through the gaps between bedroom/bathroom suites, and touching
    bedrooms/bathrooms in 17 of 20 plans. A rectangle claimed up front,
    with a corridor ring around it, is a single clean zone, can never
    touch another room (the ring is corridor), and is connected to the
    rest of the floor through that corridor -- by construction.

    The planned area is tried first, then nearby areas (slightly
    larger, then progressively smaller down to min_fraction of the
    plan) until a placement exists, so the kitchen gets as much space
    as the geometry genuinely allows rather than silently shrinking.
    """
    def free(p):
        return assignment.get(p, "x") is None

    def rect_cells(r0, c0, h, w):
        return [(r, c) for r in range(r0, r0 + h) for c in range(c0, c0 + w)]

    def ring_of(cells):
        cell_set = set(cells)
        ring = set()
        for (r, c) in cells:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb = (r + dr, c + dc)
                if nb in assignment and nb not in cell_set:
                    ring.add(nb)
        return ring

    lo = max(2, int(math.ceil(min_fraction * size)))
    hi = int(math.floor(1.25 * size))
    areas = [size]
    for d in range(1, max(size - lo, hi - size) + 1):
        if size + d <= hi:
            areas.append(size + d)
        if size - d >= lo:
            areas.append(size - d)

    for area in areas:
        dims = []
        for h in range(1, area + 1):
            if area % h == 0:
                w = area // h
                if h <= A and w <= B and min(h, w) / max(h, w) >= min_aspect:
                    dims.append((h, w))
        placements = []
        for (h, w) in dims:
            for r0 in range(0, A - h + 1):
                for c0 in range(0, B - w + 1):
                    sides = (r0 == 0) + (r0 + h == A) + (c0 == 0) + (c0 + w == B)
                    if sides == 0:
                        continue
                    cells = rect_cells(r0, c0, h, w)
                    if not all(free(p) for p in cells):
                        continue
                    ring = ring_of(cells)
                    # Ring cells must be free (to become corridor) or
                    # already a stair; anything else would mean the
                    # kitchen touches another room directly.
                    if not all(assignment[p] in (None, "CORRIDOR") for p in ring):
                        continue
                    corner = sides >= 2
                    top_left = (r0 == 0 and c0 == 0)
                    ring_free = [p for p in ring if assignment[p] is None]
                    # Prefer corners, then smaller rings (less corridor
                    # consumed), then near-square shapes.
                    score = (
                        0 if corner else 1,
                        1 if (avoid_top_left and top_left) else 0,
                        len(ring_free),
                        -min(h, w) / max(h, w),
                    )
                    placements.append((score, cells, ring_free))
        if placements:
            placements.sort(key=lambda t: t[0])
            best_key = placements[0][0][:2]
            # Random choice among equally-good placements for variety.
            top = [pl for pl in placements if pl[0][:2] == best_key and pl[0][2] <= placements[0][0][2] + 2]
            _, cells, ring_free = rng.choice(top)
            return cells, ring_free
    return None


def plan_subgrid_assignment(A, B, room_counts, seed=None, forced_positions=None,
                             room_sizes=None, corridor_target=None,
                             second_entrance_near_kitchen=False, preferred_positions=None,
                             suite_variety=True):
    """Assigns each of the A x B subgrids to a room type or "CORRIDOR".

    preferred_positions: optional {room_type: [(row, col), ...]} soft
    bias -- unlike forced_positions (a hard requirement, used for e.g.
    a staircase that MUST align exactly across floors), these are
    positions the placement tries FIRST for that room type when
    choosing where to seed each instance, falling back to the normal
    candidate pool if none of them are available. Used for vertically
    aligning bathrooms across floors (real plumbing efficiency, not a
    hard requirement -- floor-to-floor room counts can differ, so an
    exact match isn't always possible).

    Placement order is deliberately sequenced so that the entrance being
    on the border AND adjacent to the living room are both guaranteed BY
    CONSTRUCTION, not left to chance and patched up afterward:
      1. Pick a border position for the entrance.
      2. Pick living room's seed to be one of that position's direct
         neighbors, then grow its footprint from there.
      3. Grow the corridor as one connected spine STARTING FROM the
         entrance position, so the entrance is inherently part of the
         same connected corridor network, not a separate piece hoping
         to end up touching it.
      4. Place every other room in whatever's left.

    room_counts: dict like {"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1} --
    how many separate room instances of each type are wanted.

    room_sizes: optional override for how many subgrids each room type's
    instance occupies (defaults to the module-level ROOM_SIZE_SUBGRIDS).

    forced_positions: optional dict {room_type: [(a,b), ...]} placing
    specific subgrids at fixed positions before anything else -- used by
    generate_multi_floor_building to keep a staircase at the exact same
    macro position on every floor.

    Raises ValueError if the requested rooms don't fit in A*B subgrids.
    """
    sizes = room_sizes or ROOM_SIZE_SUBGRIDS
    total_requested = sum(count * sizes.get(rt, 1) for rt, count in room_counts.items())
    total_subgrids = A * B
    if total_requested > total_subgrids:
        raise ValueError(
            f"Requested rooms need {total_requested} subgrids (accounting for room sizes) but only "
            f"{total_subgrids} are available ({A}x{B}) -- increase the grid size or reduce room counts."
        )

    rng = random.Random(seed)
    all_positions = [(a, b) for a in range(A) for b in range(B)]
    assignment = {pos: None for pos in all_positions}

    def is_border(pos):
        a, b = pos
        return a == 0 or a == A - 1 or b == 0 or b == B - 1

    remaining_room_counts = dict(room_counts)
    if forced_positions:
        for room_type, positions in forced_positions.items():
            for pos in positions:
                if pos not in assignment:
                    raise ValueError(f"Forced position {pos} for '{room_type}' is outside the {A}x{B} grid")
                assignment[pos] = room_type
            size = sizes.get(room_type, 1)
            instances_satisfied = max(1, len(positions) // size) if positions else 0
            remaining_room_counts[room_type] = max(0, remaining_room_counts.get(room_type, 0) - instances_satisfied)
    room_counts = remaining_room_counts

    # High-density bed+bath reservation: place these BEFORE anything
    # else touches the grid, using the same reserved-slot mechanism
    # verified in isolation (dense_placement.py) to guarantee exact
    # counts, true bathroom-bedroom adjacency, and width matching at a
    # density the old sequential per-room placement could not reach
    # reliably. Only engages at the same threshold used when sizing the
    # grid for this case (see compute_room_sizes_and_grid) -- below it,
    # this block does nothing and the function proceeds exactly as
    # before.
    # --- Staircase first. A staircase may only touch corridor, so it is
    # placed before anything else (on the same macro cell on every floor
    # via forced_positions) and every neighbouring cell is reserved as
    # corridor. Ring cells are bridged to the main corridor further down.
    stair_ring = set()
    if (room_counts.get("STAIR", 0) > 0 and sizes.get("STAIR", 1) == 1
            and not any(t == "STAIR" for t in assignment.values())):
        corners = [(0, 0), (0, B - 1), (A - 1, 0), (A - 1, B - 1)]
        rng.shuffle(corners)
        others = [p for p in all_positions if is_border(p) and p not in corners]
        rng.shuffle(others)
        for p in corners + others:
            if assignment[p] is None:
                assignment[p] = "STAIR"
                room_counts["STAIR"] -= 1
                break
    for p in [q for q, t in assignment.items() if t == "STAIR"]:
        for n in ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1)):
            if n in assignment and assignment[n] is None:
                assignment[n] = "CORRIDOR"
                stair_ring.add(n)
    # A short corridor lane from the staircase toward the middle of the
    # floor, reserved before any room is placed, so bedrooms/balconies
    # cannot wall the staircase's ring in (verified: on upper floors a
    # forced corner staircase was enclosed in every plan). The lane
    # stops next to the centre, where the main corridor spine starts.
    centre = (A // 2, B // 2)
    for p in [q for q, t in assignment.items() if t == "STAIR"][:1]:
        dr = (1 if p[0] < centre[0] else -1) if p[0] in (0, A - 1) else 0
        dc = (1 if p[1] < centre[1] else -1) if p[1] in (0, B - 1) else 0
        cur = (p[0] + dr, p[1] + dc)
        lane = []
        horizontal_first = rng.random() < 0.5
        guard = 0
        while cur != centre and guard < A + B + 4:
            guard += 1
            if cur in assignment and assignment[cur] is None:
                lane.append(cur)
            elif cur in assignment and assignment[cur] not in ("CORRIDOR",):
                break
            if horizontal_first and cur[1] != centre[1]:
                nxt = (cur[0], cur[1] + (1 if centre[1] > cur[1] else -1))
            elif cur[0] != centre[0]:
                nxt = (cur[0] + (1 if centre[0] > cur[0] else -1), cur[1])
            elif cur[1] != centre[1]:
                nxt = (cur[0], cur[1] + (1 if centre[1] > cur[1] else -1))
            else:
                break
            if nxt == centre:
                break
            cur = nxt
        for q in lane:
            assignment[q] = "CORRIDOR"
            stair_ring.add(q)

    # Bedroom + bathroom suites: every bathroom is a rectangle as tall as
    # its bedroom, flush against the bedroom's full side, and all
    # bathrooms on the floor have identical dimensions (see
    # dense_placement.reserve_suites). Reserved BEFORE anything else
    # claims space. At high density (bed+bath >= 6) the reservation must
    # fit; below that, if it does not fit, placement falls back to the
    # sequential logic below.
    bed_n = room_counts.get("BED", 0)
    bath_n = room_counts.get("BATH", 0)
    dense_deferred_baths = 0
    if bed_n > 0:   # bedrooms without a bathroom are packed here too, in proportion-valid shapes
        import dense_placement
        occupied = {pos for pos, t in assignment.items() if t is not None}
        bed_fps, bath_fps, _, _ = dense_placement.reserve_suites(
            bed_n, bath_n, sizes.get("BED", 2), sizes.get("BATH", 1), min_buffer=1, avoid=occupied,
            max_width=B, max_height=A, rng=rng, vary=suite_variety,
        )
        out_of_bounds = any(not (0 <= r < A and 0 <= c < B) for fp in bed_fps + bath_fps for (r, c) in fp)
        already_occupied = any(assignment.get((r, c)) is not None
                               for fp in bed_fps + bath_fps for (r, c) in fp)
        if out_of_bounds or already_occupied:
            if bed_n + bath_n >= 6:
                raise ValueError(
                    "High-density bed/bath reservation did not fit within the computed grid -- "
                    "this indicates a mismatch between compute_room_sizes_and_grid's sizing and "
                    "plan_subgrid_assignment's reservation and should not happen in practice."
                )
            bed_fps, bath_fps = [], []
        if bed_fps:
            for fp in bed_fps:
                for cell in fp:
                    assignment[cell] = "BED"
            for fp in bath_fps:
                for cell in fp:
                    assignment[cell] = "BATH"
            room_counts["BED"] = 0
            room_counts["BATH"] = bath_n - len(bath_fps)
            dense_deferred_baths = room_counts["BATH"]

    placed_by_type = {}
    used_bedrooms_for_bath = set()
    reserved_entrance_slot = None

    # --- Step 0.5: reserve the kitchen as a clean rectangle in a corner
    # with a corridor ring around it, BEFORE entrance/living/spine.
    # Makes "single clean zone, never adjacent to bedroom/bathroom/
    # living room, connected via corridor" true by construction (see
    # _reserve_kitchen_with_corridor_ring). The living room's entrance
    # is then steered to the far side so the two end up opposite.
    kitchen_reserved = False
    kitchen_ring = set()
    kitchen_centroid = None
    if room_counts.get("KIT", 0) > 0:
        suites_pending = room_counts.get("BED", 0) > 0
        reserved = _reserve_kitchen_with_corridor_ring(
            assignment, A, B, sizes.get("KIT", 2), rng, avoid_top_left=suites_pending,
        )
        if reserved is not None:
            kit_cells_res, kitchen_ring = reserved
            for pos in kit_cells_res:
                assignment[pos] = "KIT"
            for pos in kitchen_ring:
                assignment[pos] = "CORRIDOR"
            placed_by_type.setdefault("KIT", []).append(kit_cells_res[0])
            room_counts["KIT"] -= 1
            kitchen_reserved = True
            kitchen_centroid = (
                sum(r for r, c in kit_cells_res) / len(kit_cells_res),
                sum(c for r, c in kit_cells_res) / len(kit_cells_res),
            )

    # --- Step 0.6: place the deferred EXTRA bathrooms (bath count >
    # bed count) deliberately, flush against a bedroom and separated
    # from every other bathroom. Left to the generic loop (after the
    # kitchen and living room had claimed their space) they ran out of
    # separated room and fell back to touching an existing bathroom,
    # merging into it -- verified: bathroom totals came out 6 instead
    # of 7. A bathroom next to a bedroom is also what the layout rules
    # require for every bathroom, not just the paired ones.
    if dense_deferred_baths > 0:
        bath_sz = sizes.get("BATH", 1)

        def _n4(pos):
            return [(pos[0] + da, pos[1] + db) for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1))]

        for _ in range(dense_deferred_baths):
            bath_cells_now = {p for p, t in assignment.items() if t == "BATH"}
            bed_cells_now = {p for p, t in assignment.items() if t == "BED"}
            too_close = {(r + dr, c + dc) for (r, c) in bath_cells_now
                         for dr in range(-2, 3) for dc in range(-2, 3) if abs(dr) + abs(dc) <= 2}
            free_now = [p for p in all_positions if assignment[p] is None and p not in too_close]
            free_set = set(free_now)
            seeds = [p for p in free_now if any(nb in bed_cells_now for nb in _n4(p))]
            rng.shuffle(seeds)
            placed_fp = None
            # every bathroom is the size of the ones already placed with the suites
            sb_h = len({r for r, _ in bath_fps[0]})
            sb_w = len({c for _, c in bath_fps[0]})
            for seed_cell in seeds[:40]:
                fp = (_try_claim_rectangle(seed_cell, sb_w, sb_h, free_set)
                      or _try_claim_rectangle(seed_cell, sb_h, sb_w, free_set)
                      or _claim_footprint_regular(seed_cell, bath_sz, free_now, rng))
                if fp and len(fp) >= bath_sz and all(c in free_set for c in fp):
                    placed_fp = fp
                    break
            if placed_fp is None:
                break  # fall through: the normal loop still tries to place it
            for pos in placed_fp:
                assignment[pos] = "BATH"
            placed_by_type.setdefault("BATH", []).append(placed_fp[0])
            room_counts["BATH"] -= 1

    # --- Step 1+2: entrance position + living room seeded as its direct
    # neighbor, guaranteeing adjacency by construction. Try every
    # available border position (not just one) until a workable
    # entrance+LIV-seed pairing is found.
    if room_counts.get("LIV", 0) > 0:
        border_free = [p for p in all_positions if assignment[p] is None and is_border(p)]
        rng.shuffle(border_free)
        if kitchen_centroid is not None:
            # Far side from the kitchen first (with a little jitter so
            # layouts still vary), putting living room and kitchen at
            # opposite ends of the floor.
            border_free.sort(key=lambda p: -(math.hypot(p[0] - kitchen_centroid[0], p[1] - kitchen_centroid[1])
                                              + rng.uniform(0, 1.5)))
        for candidate_entrance in border_free:
            a, b = candidate_entrance
            neighbor_candidates = [
                (a + da, b + db) for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if (a + da, b + db) in assignment and assignment[(a + da, b + db)] is None
            ]
            if not neighbor_candidates:
                continue
            liv_seed = rng.choice(neighbor_candidates)
            assignment[candidate_entrance] = "CORRIDOR_ENTRANCE"
            reserved_entrance_slot = candidate_entrance

            liv_size = sizes.get("LIV", 1)
            available_for_liv = [p for p in all_positions if assignment[p] is None]
            liv_candidates = [liv_seed] + [p for p in available_for_liv if p != liv_seed]

            def _liv_aspect_ratio(footprint):
                rows_ = {r for r, c in footprint}
                cols_ = {c for r, c in footprint}
                w_ = max(cols_) - min(cols_) + 1
                h_ = max(rows_) - min(rows_) + 1
                return min(w_, h_) / max(w_, h_) if max(w_, h_) > 0 else 1.0

            # Try a few times from the same seed (entrance-adjacency
            # guarantee preserved throughout) and keep the
            # best-proportioned result -- the underlying growth has
            # some randomness, and living room previously had NO
            # aspect-ratio enforcement at all here (must_use_first_candidate
            # skips the comparison _claim_footprint_best_of normally
            # does across candidates). Verified directly: only 1 of 8
            # generated living rooms met the specified 1:1.5 proportion
            # floor before this.
            best_footprint = None
            best_ar = -1.0
            for _ in range(6):
                trial = _claim_footprint_best_of(
                    liv_candidates, liv_size, available_for_liv, rng, must_use_first_candidate=True
                )
                if not trial:
                    continue
                ar = _liv_aspect_ratio(trial)
                if ar > best_ar:
                    best_footprint, best_ar = trial, ar
                if best_ar >= 0.667:
                    break
            footprint = best_footprint
            if not footprint:
                # Couldn't grow LIV at all from this neighbor -- undo and
                # try a different entrance candidate.
                assignment[candidate_entrance] = None
                reserved_entrance_slot = None
                continue

            for pos in footprint:
                assignment[pos] = "LIV"
            placed_by_type.setdefault("LIV", []).append(footprint[0])
            room_counts["LIV"] -= 1
            break

    # --- Step 2.5: for a sparse floor (very few bedrooms) with an
    # ensuite bathroom expected (bath_count <= bed_count), reserve the
    # bed+bath suite(s) NOW, before the corridor spine below claims
    # space -- the spine runs before bedrooms/bathrooms are otherwise
    # placed and greedily claims everything not yet specifically
    # requested, which starves the later ensuite-matching attempt when
    # there's only one bedroom and no second candidate to fall back to.
    # Root-caused directly: a sparse floor's bathroom ended up nowhere
    # near its bedroom because the spine had already claimed the one
    # cell that would have let them sit flush against each other.
    # Scoped narrowly (bed_count <= 2) since this is specifically a
    # sparse-floor problem, not a general one -- typical and
    # high-density (>= 6, handled separately above) requests are
    # unaffected.
    bed_n_here = room_counts.get("BED", 0)
    bath_n_here = room_counts.get("BATH", 0)
    if 0 < bath_n_here <= bed_n_here <= 2:
        import dense_placement
        claimed_now = {p for p in all_positions if assignment[p] is not None}
        free_rows = sorted({r for (r, c) in all_positions if (r, c) not in claimed_now})
        free_cols = sorted({c for (r, c) in all_positions if (r, c) not in claimed_now})
        top_left = (free_rows[0], free_cols[0]) if free_rows and free_cols else (0, 0)
        bed_fps, bath_fps, _, _ = dense_placement.reserve_bed_bath_layout_paired(
            bed_n_here, bath_n_here, sizes.get("BED", 2), sizes.get("BATH", 1),
            min_buffer=1, top_left=top_left, avoid=claimed_now,
        )
        all_suite_cells = [c for fp in bed_fps + bath_fps for c in fp]
        fits = all(0 <= r < A and 0 <= c < B for (r, c) in all_suite_cells) and \
            not any((r, c) in claimed_now for (r, c) in all_suite_cells)
        if fits and all_suite_cells:
            for fp in bed_fps:
                for cell in fp:
                    assignment[cell] = "BED"
            for fp in bath_fps:
                for cell in fp:
                    assignment[cell] = "BATH"
            placed_by_type.setdefault("BED", []).extend(fp[0] for fp in bed_fps)
            placed_by_type.setdefault("BATH", []).extend(fp[0] for fp in bath_fps)
            room_counts["BED"] -= len(bed_fps)
            room_counts["BATH"] -= len(bath_fps)
        # If it doesn't fit cleanly, fall through silently -- the
        # normal room_order loop below still places BED/BATH exactly
        # as it always has, so this is a pure best-effort improvement,
        # never a new way to fail.

    # --- Step 2.8: reserve balconies on the building's edge BEFORE the
    # corridor spine absorbs the free cells. By the time balconies were
    # placed in the normal room loop, the spine had already taken most
    # border cells, so balconies were squeezed into leftover pockets:
    # verified 15 of 30 chosen plans had every balcony cell on the
    # border, and balconies averaged 9.1 of 12 planned cells. Seeds are
    # preferred next to a bedroom or living room (the only room types a
    # balcony may have a door to, besides corridor), and a one-cell gap
    # keeps separate balconies from merging into one.
    balc_to_reserve = room_counts.get("BALC", 0)
    if balc_to_reserve > 0:
        balc_size_here = sizes.get("BALC", 1)

        def _neighbors4(pos):
            return [(pos[0] + da, pos[1] + db) for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1))]

        for _ in range(balc_to_reserve):
            existing_balc = {p for p, t in assignment.items() if t == "BALC"}
            halo = {nb for p in existing_balc for nb in _neighbors4(p)}
            free_cells = {p for p in all_positions if assignment[p] is None and p not in halo}
            partners = {p for p, t in assignment.items() if t in ("LIV", "BED")}
            free_border = [p for p in free_cells if is_border(p)]
            preferred = [p for p in free_border if any(nb in partners for nb in _neighbors4(p))]
            rng.shuffle(preferred)
            rng.shuffle(free_border)
            placed_fp = None
            # A balcony must not touch a bathroom, kitchen or staircase
            # (even diagonally): it would take the shared boundary line
            # and shorten them. Try that first; fall back if nothing fits.
            blocked = {(r + dr, c + dc)
                       for (r, c), t in assignment.items() if t in ("BATH", "KIT", "STAIR")
                       for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
            for allowed_cells in (free_cells - blocked, free_cells):
                for seed_cell in (preferred + [p for p in free_border if p not in set(preferred)])[:60]:
                    if seed_cell not in allowed_cells:
                        continue
                    fp = _claim_border_strip_footprint(seed_cell, balc_size_here, allowed_cells, A, B)
                    if fp and len(fp) >= balc_size_here:
                        placed_fp = fp
                        break
                if placed_fp is not None:
                    break
            if placed_fp is None:
                break  # leave any remaining balconies to the normal room loop
            for pos in placed_fp:
                assignment[pos] = "BALC"
            placed_by_type.setdefault("BALC", []).append(placed_fp[0])
            room_counts["BALC"] -= 1

    # --- Step 3: grow the corridor spine from the grid center (reliable,
    # maximum open space to grow into -- seeding it AT the entrance
    # instead, right next to the now-large living room, was tried first
    # and made the spine prone to getting boxed in early, dropping
    # macro-connectivity success from ~80% to ~20%). The entrance is
    # then explicitly bridged to this spine afterward if it doesn't
    # already happen to be adjacent to it.
    other_requested = sum(count * sizes.get(rt, 1) for rt, count in room_counts.items())
    unclaimed = [p for p in all_positions if assignment[p] is None]
    # Reserve a small margin below the full available space for a
    # potential entrance-to-spine bridge (below) -- without this, the
    # bridge path adds cells beyond what was budgeted when sizing the
    # grid, eating into space other rooms needed and causing a hard
    # "ran out of subgrids" failure. The bridge is normally short (the
    # entrance and LIV are placed first, while the grid is still mostly
    # open), so a small fixed margin covers it in practice.
    bridge_margin = 3 if reserved_entrance_slot is not None else 0
    spine_size = max(1, len(unclaimed) - other_requested - bridge_margin)

    claimed_positions = {p for p in all_positions if assignment[p] is not None}
    center = (A // 2, B // 2)
    spine_seed = center if assignment.get(center) is None else (rng.choice(unclaimed) if unclaimed else None)
    if spine_seed is not None:
        forbidden = claimed_positions - {spine_seed}
        spine = _grow_connected_region(A, B, spine_size, spine_seed, rng, forbidden=forbidden)
    else:
        spine = set()
    for pos in spine:
        if assignment[pos] is None:
            assignment[pos] = "CORRIDOR"

    if reserved_entrance_slot is not None:
        assignment[reserved_entrance_slot] = "CORRIDOR_ENTRANCE"  # keep its special marking
        a, b = reserved_entrance_slot
        already_adjacent = any((a + da, b + db) in spine for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
        if not already_adjacent and spine:
            claimed_now = {p for p in all_positions if assignment[p] is not None} - {reserved_entrance_slot}
            bridge_path = _bridge_to_region(A, B, reserved_entrance_slot, spine, claimed_now)
            if bridge_path:
                for pos in bridge_path:
                    assignment[pos] = "CORRIDOR"
                    spine.add(pos)

    if kitchen_ring and spine:
        ring_touches_spine = any(
            (r + dr, c + dc) in spine for (r, c) in kitchen_ring for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
        )
        if not ring_touches_spine:
            claimed_now = {p for p in all_positions if assignment[p] is not None}
            best_path = None
            for ring_cell in kitchen_ring:
                path = _bridge_to_region(A, B, ring_cell, spine, claimed_now - {ring_cell})
                if path is not None and (best_path is None or len(path) < len(best_path)):
                    best_path = path
            if best_path:
                for pos in best_path:
                    assignment[pos] = "CORRIDOR"
                    spine.add(pos)

    if stair_ring and spine:
        ring_touches_spine = any(
            (r + dr, c + dc) in spine for (r, c) in stair_ring for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
        ) or bool(stair_ring & spine)
        if not ring_touches_spine:
            claimed_now = {p for p in all_positions if assignment[p] is not None}
            best_path = None
            for ring_cell in stair_ring:
                path = _bridge_to_region(A, B, ring_cell, spine, claimed_now - {ring_cell})
                if path is not None and (best_path is None or len(path) < len(best_path)):
                    best_path = path
            if best_path:
                for pos in best_path:
                    assignment[pos] = "CORRIDOR"
                    spine.add(pos)
        spine |= stair_ring

    def is_spine_adjacent(pos):
        a, b = pos
        return any((a + da, b + db) in spine for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))

    # --- Step 4: place every remaining room (including any extra LIV
    # instances beyond the first, which is already placed above) in
    # whatever's left.
    room_order = []
    if room_counts.get("LIV", 0) > 0:
        room_order.append("LIV")
    remaining_types = [rt for rt, _ in sorted(room_counts.items(), key=lambda kv: -kv[1]) if rt != "LIV"]
    remaining_types.sort(key=lambda rt: {"BED": 0, "KIT": 0.5, "STAIR": 0.5, "BATH": 1, "BALC": 1}.get(rt, 2))
    room_order += remaining_types

    for room_type in room_order:
        count = room_counts[room_type]
        size = sizes.get(room_type, 1)
        placed_by_type.setdefault(room_type, [])

        for i in range(count):
            remaining_positions = [p for p in all_positions if assignment[p] is None]
            rng.shuffle(remaining_positions)
            if not remaining_positions:
                raise ValueError(
                    f"Ran out of available subgrids while placing room type '{room_type}' -- "
                    f"requested counts are too dense for a {A}x{B} grid."
                )

            if room_type == "KIT":
                # Kitchens are placed on the building's exterior wall
                # whenever possible -- real kitchens need an exterior
                # wall for windows/ventilation/exhaust, and a kitchen
                # boxed entirely into the interior isn't realistic.
                # Preference order: a CORNER position (on two borders
                # at once) is tried first, since a corner naturally
                # keeps a room away from the middle of the floor where
                # bedroom/bathroom suites tend to cluster, and puts it
                # at the opposite extreme from a centrally-seeded
                # living room; among corners (or, failing that, any
                # border position), one seed with ZERO bedroom or
                # bathroom neighbors is required if any such seed
                # exists at all -- kitchen must never be adjacent to
                # either, per explicit instruction, stronger than the
                # earlier "not boxed in on 3+ sides by bedroom only"
                # check; not adjacent to living room either (kept
                # separate, not open-plan); and among what's left,
                # preferring the position farthest from living room's
                # centroid, so kitchen and living room end up on
                # opposite sides of the floor where possible.
                border_positions = [p for p in remaining_positions if is_border(p)]
                liv_cells = {p for p, rt in assignment.items() if rt == "LIV"}
                bed_cells = {p for p, rt in assignment.items() if rt == "BED"}
                bath_cells = {p for p, rt in assignment.items() if rt == "BATH"}
                bed_or_bath_cells = bed_cells | bath_cells

                def is_corner(p):
                    r, c = p
                    return (r == 0 or r == A - 1) and (c == 0 or c == B - 1)

                def bed_bath_neighbor_count(p):
                    r, c = p
                    return sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                               if (r + dr, c + dc) in bed_or_bath_cells)

                corner_positions = [p for p in border_positions if is_corner(p)]
                search_order = [corner_positions, border_positions]
                pool = None
                for candidate_group in search_order:
                    if not candidate_group:
                        continue
                    zero_touch = [p for p in candidate_group if bed_bath_neighbor_count(p) == 0]
                    if zero_touch:
                        pool = zero_touch
                        break
                if pool is None:
                    # No seed avoids bed/bath entirely -- fall back to
                    # the looser "fewer than 3 neighbors" threshold
                    # rather than an unconstrained choice.
                    pool = [p for p in border_positions if bed_bath_neighbor_count(p) < 3] or border_positions
                pool_not_liv = [
                    p for p in pool
                    if not any((p[0] + da, p[1] + db) in liv_cells for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                ]
                pool = pool_not_liv or pool or remaining_positions
                if liv_cells:
                    liv_r = sum(p[0] for p in liv_cells) / len(liv_cells)
                    liv_c = sum(p[1] for p in liv_cells) / len(liv_cells)
                    pool = sorted(pool, key=lambda p: -((p[0] - liv_r) ** 2 + (p[1] - liv_c) ** 2))
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])
            elif room_type == "BALC":
                # Balconies must be on the exterior wall (an interior
                # balcony makes no sense) and are placed adjacent to a
                # living room or bedroom whenever possible, matching
                # room_connections.py's balcony connection preference.
                border_positions = [p for p in remaining_positions if is_border(p)]
                liv_bed_cells = {p for p, rt in assignment.items() if rt in ("LIV", "BED")}
                border_and_adjacent = [
                    p for p in border_positions
                    if any((p[0] + da, p[1] + db) in liv_bed_cells for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                ]
                pool = border_and_adjacent or border_positions or remaining_positions
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])
            elif room_type == "BATH" and room_counts.get("BATH", 0) <= room_counts.get("BED", 0):
                # Bathrooms are placed adjacent to an already-placed
                # bedroom whenever there are enough bedrooms to go
                # around -- an ensuite arrangement, matching
                # room_connections.py's bathroom-to-bedroom connection
                # preference (which can only succeed if they're actually
                # next to each other in the first place). Preferentially
                # placed flush against a side of the bedroom with a
                # matching width/height, as if partitioned off from the
                # bedroom's own footprint -- falls back to plain
                # adjacency (any available cell touching a bedroom) if
                # no such matching flush placement exists.
                #
                # A vertical-alignment-across-floors bias was tried
                # here (using preferred_positions to try placing a
                # bathroom directly at a previous floor's location)
                # but verified to cause a real regression -- bathroom-
                # bedroom adjacency dropped from 100% to 62.5% because
                # the direct placement bypassed both the width-matching
                # rule and the one-bathroom-per-bedroom tracking that
                # this ensuite-matching path has. The gain it produced
                # (stacking improved only from 12.5% to 25%) wasn't
                # worth that cost, so this is reverted to the
                # known-good ensuite-only behavior; vertical bathroom
                # alignment across floors remains unresolved.
                bath_footprint, matched_bed = _place_bathroom_matching_bedroom(
                    placed_by_type.get("BED", []), assignment, size, remaining_positions, used_bedrooms_for_bath,
                )
                if bath_footprint is not None:
                    for pos in bath_footprint:
                        assignment[pos] = room_type
                    placed_by_type[room_type].append(bath_footprint[0])
                    used_bedrooms_for_bath.add(matched_bed)
                    continue
                bed_cells = {p for p, rt in assignment.items() if rt == "BED"}
                bed_adjacent = [
                    p for p in remaining_positions
                    if any((p[0] + da, p[1] + db) in bed_cells for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                ]
                pool = bed_adjacent if bed_adjacent else remaining_positions
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])
            elif room_type == "LIV":
                spine_adjacent = [p for p in remaining_positions if is_spine_adjacent(p)]
                pool = spine_adjacent or remaining_positions
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])
            elif room_type == "STAIR":
                # Staircases are placed on the building's exterior wall
                # whenever possible -- real staircases (especially ones
                # visible from outside, or needing natural light from a
                # nearby window/vent shaft) are conventionally aligned
                # to an exterior wall rather than boxed into the
                # interior, matching the same preference already
                # applied to kitchens above.
                border_positions = [p for p in remaining_positions if is_border(p)]
                pool = border_positions if border_positions else remaining_positions
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])
            else:
                pool = remaining_positions
                seed_pos = _pick_spaced_position(pool, placed_by_type[room_type])

            # Try the preferred (spaced/bordered/adjacent) position
            # first, then a few other candidates from the same pool if
            # it falls short of the full requested size -- a seed
            # position can get boxed in for reasons unrelated to which
            # position was "best" by the placement heuristic, and a
            # shortfall here is what creates disconnected corridor
            # orphans later (see _claim_footprint_best_of).
            candidates = [seed_pos] + [p for p in pool if p != seed_pos]

            if room_type in ("BED", "BATH"):
                # Two separate instances of the same room type must
                # never end up physically touching -- if they do, the
                # cell-level room grid shows them as one single
                # contiguous blob (regardless of whether there's a wall
                # or a door between them), which gets counted as ONE
                # room instead of two, silently reducing the actual
                # room count below what was requested. Verified
                # directly: a 5-bedroom request produced a raw
                # component spanning 117 cells (versus ~50-70 for a
                # normal single bedroom) that was actually 2-3 merged
                # bedrooms, only 3 components found instead of 5.
                same_type_cells = {p for p, rt in assignment.items() if rt == room_type}

                def touches_same_type(footprint):
                    # Checked with a buffer of 2 cells, not just
                    # immediate (1-cell) adjacency -- verified directly
                    # that two same-type macro instances separated by
                    # only a single corridor subgrid still ended up
                    # fully merged at the cell level after the WFC
                    # solve (one case: 3 separate bedroom macro
                    # instances, each with a corridor gap between them,
                    # collapsing into one 177-cell component). The
                    # overlapping subgrid convention can bleed a room's
                    # tiles across a single-subgrid gap; requiring 2
                    # cells of clearance instead of 1 accounts for that.
                    fp_set = set(footprint)
                    for (r, c) in footprint:
                        for dr in range(-2, 3):
                            for dc in range(-2, 3):
                                if abs(dr) + abs(dc) > 2:
                                    continue
                                neighbor = (r + dr, c + dc)
                                if neighbor in same_type_cells and neighbor not in fp_set:
                                    return True
                    return False

                def macro_aspect_ratio(footprint):
                    rows_ = {r for r, c in footprint}
                    cols_ = {c for r, c in footprint}
                    w_ = max(cols_) - min(cols_) + 1
                    h_ = max(rows_) - min(rows_) + 1
                    return min(w_, h_) / max(w_, h_) if max(w_, h_) > 0 else 1.0

                # A bedroom whose width is less than 30% of its length
                # reads as a corridor-like sliver, not a usable room --
                # verified directly in a generated floor plan (a
                # bedroom spanning nearly the full height of the grid
                # at barely 1/6th the width). Enforced as a genuine
                # floor, not just a soft preference: candidates below
                # it are rejected outright when any better option
                # exists, checked together with the same-type-adjacency
                # requirement above since both come from the same
                # candidate search. Threshold of 0.667 implements the
                # specified 1:1.2 to 1:1.5 length-to-width proportional
                # layout rule for habitable spaces (bedrooms and living
                # room) -- 1:1.5 is the more permissive end of that
                # range (1/1.5 = 0.667), used as the floor rather than
                # the stricter 1:1.2 end, to keep this reachable
                # alongside every other constraint already competing
                # for space in the same footprint search.
                min_aspect_ratio = 0.667 if room_type in ("BED", "LIV") else 0.0

                def claim(seed_pos):
                    """A footprint for this room at seed_pos; bedrooms only as proportion-valid rectangles."""
                    if room_type != "BED":
                        return _claim_footprint_regular(seed_pos, size, remaining_positions, rng)
                    import dense_placement
                    available = set(remaining_positions)
                    for w, h in dense_placement.bed_shapes_at_least(size, 0, rng):
                        claimed = _try_claim_rectangle(seed_pos, w, h, available) or _try_claim_rectangle(seed_pos, h, w, available)
                        if claimed is not None:
                            return claimed
                    return None

                extra_candidate_limit = 60 if (room_counts.get("BED", 0) + room_counts.get("BATH", 0) >= 8) else 20
                extra_candidates = [p for p in remaining_positions if p not in candidates][:extra_candidate_limit]
                broader_candidates = candidates + extra_candidates

                # Pass 1: satisfy both constraints together.
                footprint = None
                for candidate_seed in broader_candidates:
                    trial = claim(candidate_seed)
                    if (trial is not None and len(trial) >= size and not touches_same_type(trial)
                            and macro_aspect_ratio(trial) >= min_aspect_ratio):
                        footprint = trial
                        break

                # Pass 2: relax same-type-adjacency, but keep the
                # aspect-ratio floor -- an elongated sliver is the more
                # severe, more visible problem of the two.
                if footprint is None and min_aspect_ratio > 0:
                    for candidate_seed in broader_candidates:
                        trial = claim(candidate_seed)
                        if trial is not None and len(trial) >= size and macro_aspect_ratio(trial) >= min_aspect_ratio:
                            footprint = trial
                            break

                # Pass 3: relax the aspect-ratio floor too, but keep
                # trying to avoid same-type adjacency.
                if footprint is None:
                    for candidate_seed in broader_candidates:
                        trial = claim(candidate_seed)
                        if trial is not None and len(trial) >= size and not touches_same_type(trial):
                            footprint = trial
                            break

                if footprint is None:
                    # Neither constraint could be satisfied by any
                    # candidate while still reaching full size. Before
                    # falling back to the fully unconstrained search
                    # (which ignores same-type adjacency entirely and
                    # was verified to merge multiple same-type rooms
                    # into one -- 3 separate bathrooms collapsing into
                    # a single component, silently violating the
                    # requested count), try accepting a SMALLER
                    # footprint that still avoids same-type touching.
                    # A smaller-but-separate room is correctly counted;
                    # a full-size-but-merged one is not.
                    best_partial = None
                    for candidate_seed in broader_candidates:
                        trial = _claim_footprint_regular(candidate_seed, size, remaining_positions, rng)
                        if trial is None:
                            trial = _claim_footprint(candidate_seed, size, remaining_positions, None)
                        if not trial:
                            continue
                        non_touching_prefix = []
                        fp_so_far = set()
                        for cell in trial:
                            fp_so_far.add(cell)
                            if touches_same_type(list(fp_so_far)):
                                fp_so_far.discard(cell)
                                break
                            non_touching_prefix.append(cell)
                        if non_touching_prefix and (best_partial is None or len(non_touching_prefix) > len(best_partial)):
                            best_partial = non_touching_prefix
                    if best_partial:
                        footprint = best_partial

                if footprint is None:
                    # Fall back to the ordinary search as an absolute
                    # last resort (a room that's oddly shaped or
                    # touching another is still better than a missing
                    # one).
                    footprint = _claim_footprint_best_of(candidates, size, remaining_positions, rng)
            elif room_type == "BALC":
                # Grow as a thin strip along the border edge the seed
                # sits on, rather than the generic grower's blocky,
                # inward-extending shape -- a real balcony runs along
                # the outside wall, not deep into the floor's
                # interior. Falls back to the generic grower only if
                # no edge-strip large enough exists near this seed.
                footprint = _claim_border_strip_footprint(seed_pos, size, remaining_positions, A, B)
                if footprint is None:
                    footprint = _claim_footprint_best_of(candidates, size, remaining_positions, rng)
            elif room_type == "KIT":
                # Foolproof adjacency check: the seed-level filter
                # above reduces how often this happens, but a seed
                # that starts clear of bed/bath can still grow into a
                # boxed-in footprint if that's the only direction left
                # to expand into. This tries multiple candidates and
                # picks whichever ACTUAL GROWN FOOTPRINT best satisfies
                # BOTH: (1) lowest bed-or-bath-touching fraction on its
                # own border (never touching either is required if any
                # candidate achieves it), and (2) a clean, single-zone
                # shape rather than an irregular L/cross -- measured as
                # the footprint's fill ratio within its own bounding
                # box (a true rectangle scores 1.0; a plus/cross shape
                # squeezed between suites scores much lower).
                bed_bath_cells_for_check = {p for p, rt in assignment.items() if rt in ("BED", "BATH")}

                def kit_bed_bath_ratio(fp):
                    fp_set = set(fp)
                    border_cells, touching = 0, 0
                    for (r, c) in fp:
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nb = (r + dr, c + dc)
                            if nb in fp_set:
                                continue
                            border_cells += 1
                            if nb in bed_bath_cells_for_check:
                                touching += 1
                    return touching / border_cells if border_cells > 0 else 0.0

                def kit_fill_ratio(fp):
                    rows_ = {r for r, c in fp}
                    cols_ = {c for r, c in fp}
                    bbox_area = (max(rows_) - min(rows_) + 1) * (max(cols_) - min(cols_) + 1)
                    return len(fp) / bbox_area if bbox_area > 0 else 0.0

                extra_kit_candidates = [p for p in remaining_positions if p not in candidates][:40]
                kit_try_candidates = candidates + extra_kit_candidates
                best_fp, best_score = None, (1.0, 0.0)  # (adjacency ratio, -fill_ratio); lower is better
                for candidate_seed in kit_try_candidates:
                    trial = _claim_footprint_best_of([candidate_seed], size, remaining_positions, rng)
                    if not trial or len(trial) < size:
                        continue
                    score = (kit_bed_bath_ratio(trial), -kit_fill_ratio(trial))
                    if score < best_score:
                        best_fp, best_score = trial, score
                    if best_score == (0.0, -1.0):
                        break
                footprint = best_fp if best_fp is not None else _claim_footprint_best_of(
                    candidates, size, remaining_positions, rng
                )
            else:
                footprint = _claim_footprint_best_of(candidates, size, remaining_positions, rng)
            if footprint:
                seed_pos = footprint[0]

            for pos in footprint:
                assignment[pos] = room_type
            placed_by_type[room_type].append(seed_pos)

    # --- Optional second entrance near the kitchen (e.g. a service/back
    # door for deliveries and trash) -- reserved AFTER all rooms
    # (including KIT) are placed, since it needs to know where the
    # kitchen actually ended up. Converts a border corridor cell
    # adjacent to KIT into a second CORRIDOR_ENTRANCE, mirroring the
    # entrance+LIV construction above but for KIT instead.
    second_entrance_slot = None
    if second_entrance_near_kitchen and (room_counts.get("KIT", 0) > 0 or kitchen_reserved):
        kit_cells = {p for p, rt in assignment.items() if rt == "KIT"}
        # The entrance goes on a border corridor cell next to the kitchen (the
        # kitchen's corridor ring supplies them). It is NOT carved out of a
        # kitchen cell: a kitchen is only a few cells, so that made it an
        # L-shape (or removed it), the plan was never clean, the room count
        # never matched and the solver spent every attempt failing. The tile
        # solve decides where in that subgrid the entrance tile lands.
        kit_adjacent_border_cor = [
            p for p in all_positions
            if assignment[p] == "CORRIDOR" and is_border(p)
            and any((p[0] + da, p[1] + db) in kit_cells for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
        ]
        if kit_adjacent_border_cor:
            second_entrance_slot = rng.choice(kit_adjacent_border_cor)
            assignment[second_entrance_slot] = "CORRIDOR_ENTRANCE"

    # Fallback: if LIV was requested but no valid entrance+LIV pairing
    # was ever found in Step 1+2 (e.g. an extremely dense/oddly-shaped
    # grid), fall back to the previous best-effort approach so
    # generation can still proceed rather than hard-failing.
    if reserved_entrance_slot is None:
        border_spine = [p for p in spine if is_border(p)]
        liv_positions = {p for p, rt in assignment.items() if rt == "LIV"}
        near_liv = [
            p for p in border_spine
            if any((p[0] + da, p[1] + db) in liv_positions for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
        ]
        candidates = near_liv or border_spine or list(spine)
        if candidates:
            reserved_entrance_slot = rng.choice(candidates)
            assignment[reserved_entrance_slot] = "CORRIDOR_ENTRANCE"

    # Any positions still unassigned (a small "slush" of cells can end up
    # here from the bridge_margin reserved above but not fully used --
    # blindly labeling them "CORRIDOR" without checking adjacency was
    # exactly what caused disconnected orphan cells in practice). Absorb
    # any that already touch the spine directly, then explicitly bridge
    # (BFS through remaining unclaimed cells) any that don't, so nothing
    # ends up corridor-labeled without actually being connected to it.
    leftover = [pos for pos in all_positions if assignment[pos] is None]
    changed = True
    while changed and leftover:
        changed = False
        still_leftover = []
        for pos in leftover:
            a, b = pos
            if any((a + da, b + db) in spine for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                assignment[pos] = "CORRIDOR"
                spine.add(pos)
                changed = True
            else:
                still_leftover.append(pos)
        leftover = still_leftover

    for pos in leftover:
        claimed_now = {p for p in all_positions if assignment[p] is not None} - {pos}
        bridge_path = _bridge_to_region(A, B, pos, spine, claimed_now)
        assignment[pos] = "CORRIDOR"
        spine.add(pos)
        if bridge_path:
            for bpos in bridge_path:
                assignment[bpos] = "CORRIDOR"
                spine.add(bpos)

    return assignment


def ensure_entrance_on_border(tile_id_grid, tileset, verbose=False):
    """Ensure every entrance cell is on the true perimeter of the whole
    M x N grid (row 0, row M-1, col 0, or col N-1) -- a real building's
    front door is always on the exterior wall, never floating in the
    interior. Handles any number of entrances (normally 1, or 2 when a
    second entrance near the kitchen was requested): each one that needs
    relocating is moved to a border COR cell, preferring one that
    preserves whatever room it was already adjacent to (LIV or KIT) --
    so a kitchen-side entrance doesn't get relocated to a spot next to
    the living room instead, silently merging the two entrances'
    purposes. Falls back to LIV-adjacency by default (matching the
    single-entrance case), then any border COR cell.

    This runs independently of, and takes priority over, living-room
    (or kitchen) adjacency -- being on the exterior wall is the more
    fundamental physical requirement.

    Returns (grid, all_on_border). all_on_border is False only if some
    entrance couldn't be placed on the border at all.
    """
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))
    from validity import find_entrance_cells

    grid = [row[:] for row in tile_id_grid]
    rows, cols = len(grid), len(grid[0])

    def is_border_cell(r, c):
        return r == 0 or r == rows - 1 or c == 0 or c == cols - 1

    def cells_of(room_type):
        return {
            (r, c) for r in range(rows) for c in range(cols)
            if tileset.tiles[grid[r][c]].room_type == room_type
        }

    def is_adjacent_to(pos, cell_set):
        r, c = pos
        return any((r + dr, c + dc) in cell_set for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)))

    def affinity_of(pos):
        if is_adjacent_to(pos, cells_of("LIV")):
            return "LIV"
        if is_adjacent_to(pos, cells_of("KIT")):
            return "KIT"
        return None

    def find_cor_substitute(r, c):
        current = tileset.tiles[grid[r][c]]
        for tid, t in tileset.tiles.items():
            if t.room_type == "COR" and all(t.edge(d) == current.edge(d) for d in ("n", "s", "w", "e")):
                return tid
        return None

    def find_ent_substitute(r, c):
        current = tileset.tiles[grid[r][c]]
        for tid, t in tileset.tiles.items():
            if t.room_type == "ENT" and all(t.edge(d) == current.edge(d) for d in ("n", "s", "w", "e")):
                return tid
        return None

    all_on_border = True
    entrances = find_entrance_cells(grid, tileset)
    used_targets = set()

    for entrance_pos in entrances:
        affinity = affinity_of(entrance_pos)

        no_targets_exist = not cells_of("LIV") and not cells_of("KIT")
        if is_border_cell(*entrance_pos) and (affinity is not None or no_targets_exist):
            # Already on the border with a real affinity (LIV or KIT),
            # or there's no LIV/KIT anywhere to be adjacent to -- fine as-is.
            continue

        liv_cells = cells_of("LIV")
        kit_cells = cells_of("KIT")
        border_cor_cells = [
            (r, c) for r in range(rows) for c in range(cols)
            if is_border_cell(r, c) and tileset.tiles[grid[r][c]].room_type == "COR"
            and (r, c) not in used_targets
        ]

        def sort_key(pos, affinity=affinity, liv_cells=liv_cells, kit_cells=kit_cells):
            if affinity == "KIT":
                return 0 if is_adjacent_to(pos, kit_cells) else 1
            return 0 if is_adjacent_to(pos, liv_cells) else 1
        border_cor_cells.sort(key=sort_key)

        target = None
        new_ent = None
        for (r, c) in border_cor_cells:
            substitute = find_ent_substitute(r, c)
            if substitute is not None:
                target, new_ent = (r, c), substitute
                break

        if target is None:
            all_on_border = False
            continue

        old_as_cor = find_cor_substitute(*entrance_pos)
        if old_as_cor is not None:
            grid[entrance_pos[0]][entrance_pos[1]] = old_as_cor

        grid[target[0]][target[1]] = new_ent
        used_targets.add(target)
        if verbose:
            print(f"  Moved entrance to border cell {target} (affinity={affinity}).")

    return grid, all_on_border


def ensure_living_side_entrance(tile_id_grid, tileset, verbose=False):
    """Make sure one entrance touches the living room.

    The planner puts the main entrance in a corridor cell beside the living
    room, but inside that cell the solver can place the entrance tile where it
    does not touch the living room, and the entrance cap then keeps whichever
    entrances touch something, which can be two at the kitchen and none at the
    living room. If no entrance touches the living room, one is moved onto a
    border corridor tile that does: a tile with identical edges is swapped in
    on both tiles (as ensure_entrance_on_border does), so nothing structural
    changes. The entrance touching the kitchen, if any, is the one that stays;
    with no suitable tile the grid is left as it is.

    Returns (grid, ok): ok is False only when the living room has no entrance
    and none could be moved there."""
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))
    from validity import find_entrance_cells

    grid = [row[:] for row in tile_id_grid]
    rows, cols = len(grid), len(grid[0])
    kind = lambda r, c: tileset.tiles[grid[r][c]].room_type
    cells_of = lambda room_type: {(r, c) for r in range(rows) for c in range(cols) if kind(r, c) == room_type}
    touches = lambda pos, cells: any((pos[0] + dr, pos[1] + dc) in cells for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)))
    living, kitchen = cells_of("LIV"), cells_of("KIT")
    entrances = find_entrance_cells(grid, tileset)
    if not living or not entrances or any(touches(e, living) for e in entrances):
        return grid, True

    def same_edges(tile_id, room_type):
        edges = {d: tileset.tiles[tile_id].edge(d) for d in ("n", "s", "w", "e")}
        return next((tid for tid, t in tileset.tiles.items()
                     if t.room_type == room_type and all(t.edge(d) == edges[d] for d in edges)), None)

    # the entrance that does not touch the kitchen is moved first (the kitchen's stays)
    movers = sorted(entrances, key=lambda e: touches(e, kitchen))
    targets = [(r, c) for r in range(rows) for c in range(cols)
               if (r in (0, rows - 1) or c in (0, cols - 1)) and kind(r, c) == "COR" and touches((r, c), living)]
    for mover in movers:
        for r, c in targets:
            new_entrance, old_corridor = same_edges(grid[r][c], "ENT"), same_edges(grid[mover[0]][mover[1]], "COR")
            if new_entrance is not None and old_corridor is not None:
                grid[r][c], grid[mover[0]][mover[1]] = new_entrance, old_corridor
                if verbose:
                    print(f"  Moved the entrance at {mover} to {(r, c)}, beside the living room.")
                return grid, True
    return grid, False


def ensure_living_room_entrance_door(tile_id_grid, tileset, verbose=False):
    """Ensure the entrance is directly door-connected to the living room.

    Restricting ENT tiles to a single corridor subgrid adjacent to LIV
    (see find_entrance_hint_subgrid / plan_subgrid_assignment) only gets
    the entrance into the right *subgrid* -- within that subgrid's C x C
    cells, the entrance can still land anywhere, most of which don't
    actually border the LIV subgrid. This actively relocates the
    entrance if needed: if it isn't already adjacent to a LIV cell, find
    a corridor (COR) cell that IS adjacent to LIV, convert it to an
    entrance (matching edges via the same substitution technique as
    repair.py), open a door to the living room, and convert the old
    entrance cell back to plain corridor.

    Returns (grid, connected). connected is False only if no COR cell
    adjacent to any LIV cell could be found and converted at all --
    overall reachability is still guaranteed separately by repair.py,
    just not necessarily via one direct door in that rare case.
    """
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))
    from wfc_core import DIRS, OPPOSITE
    from validity import find_entrance_cells
    from wall_cleanup import _find_edge_substitute

    grid = [row[:] for row in tile_id_grid]
    rows, cols = len(grid), len(grid[0])
    entrances = find_entrance_cells(grid, tileset)
    er, ec = entrances[0] if entrances else (None, None)

    def try_connect(cell_r, cell_c, is_already_entrance):
        """Attempt to establish cell_r,cell_c as a LIV-adjacent entrance
        with a door open to that LIV cell. Returns True on success."""
        tile = tileset.tiles[grid[cell_r][cell_c]]
        for direction, (dr, dc) in DIRS.items():
            nr, nc = cell_r + dr, cell_c + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue
            if tileset.tiles[grid[nr][nc]].room_type != "LIV":
                continue

            opp = OPPOSITE[direction]
            if not is_already_entrance:
                new_ent = _find_edge_substitute(tileset, grid[cell_r][cell_c], direction, "D", room_type="ENT")
            elif tile.edge(direction) == "D":
                return True
            else:
                new_ent = _find_edge_substitute(tileset, grid[cell_r][cell_c], direction, "D")
            new_liv = _find_edge_substitute(tileset, grid[nr][nc], opp, "D")
            if new_ent is not None and new_liv is not None:
                grid[cell_r][cell_c] = new_ent
                grid[nr][nc] = new_liv
                return True
        return False

    # First, see if the existing entrance (if any) is already adjacent to LIV.
    if er is not None and try_connect(er, ec, is_already_entrance=True):
        if verbose:
            print(f"  Entrance at ({er},{ec}) connected directly to an adjacent living room.")
        return grid, True

    # Either no entrance exists yet, or it's not adjacent to LIV -- look
    # for a COR cell that IS adjacent to LIV and establish/relocate the
    # entrance there instead. Restricted to border cells only, so this
    # can never undo the exterior-wall guarantee from
    # ensure_entrance_on_border (which should always be called first).
    def is_border_cell(r, c):
        return r == 0 or r == rows - 1 or c == 0 or c == cols - 1

    for r in range(rows):
        for c in range(cols):
            if not is_border_cell(r, c):
                continue
            if tileset.tiles[grid[r][c]].room_type != "COR":
                continue
            if try_connect(r, c, is_already_entrance=False):
                if er is not None:
                    # Revert the old entrance cell back to a plain
                    # corridor tile with the exact same edges (so
                    # nothing else it was already validly connected to
                    # breaks).
                    old_entrance_tile = tileset.tiles[grid[er][ec]]
                    old_as_cor = None
                    for tid, t in tileset.tiles.items():
                        if t.room_type == "COR" and all(
                            t.edge(d) == old_entrance_tile.edge(d) for d in ("n", "s", "w", "e")
                        ):
                            old_as_cor = tid
                            break
                    if old_as_cor is not None:
                        grid[er][ec] = old_as_cor
                if verbose:
                    action = "Relocated entrance" if er is not None else "Created entrance"
                    print(f"  {action} at ({r},{c}), now adjacent to living room (border-preserving).")
                return grid, True

    return grid, False


def find_entrance_hint_subgrid(A, B, assignment):
    """If a LIV subgrid exists, return the position of a CORRIDOR subgrid
    orthogonally adjacent to it -- the subgrid that should host the
    entrance, so the living room and the front door end up directly
    connected rather than merely reachable via a longer path. Returns
    None if there's no LIV subgrid, or no adjacent CORRIDOR subgrid
    (e.g. a LIV subgrid boxed in entirely by other rooms)."""
    liv_positions = [pos for pos, rt in assignment.items() if rt == "LIV"]
    if not liv_positions:
        return None

    for (a, b) in liv_positions:
        for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = (a + da, b + db)
            if assignment.get(neighbor) == "CORRIDOR":
                return neighbor
    return None


def _room_footprint_at(assignment, seed_pos, room_type):
    """Find every cell belonging to the SAME room instance as seed_pos
    (BFS over same-room-type physical adjacency within `assignment`) --
    used to recover a specific bedroom's actual placed footprint so its
    real width/height can be read off, since assignment only records
    which macro subgrid holds which room TYPE, not which specific room
    INSTANCE each subgrid belongs to."""
    from collections import deque
    visited = {seed_pos}
    queue = deque([seed_pos])
    cells = [seed_pos]
    while queue:
        r, c = queue.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = (r + dr, c + dc)
            if neighbor in visited or assignment.get(neighbor) != room_type:
                continue
            visited.add(neighbor)
            queue.append(neighbor)
            cells.append(neighbor)
    return cells


def _rectangle_dimensions(cells):
    """(width, height) of a cell list's bounding box."""
    rows = sorted({r for r, c in cells})
    cols = sorted({c for r, c in cells})
    return (cols[-1] - cols[0] + 1), (rows[-1] - rows[0] + 1)


def _place_bathroom_matching_bedroom(bed_seed_positions, assignment, bath_size, available_positions, used_bedrooms):
    """Place a bathroom so it's architecturally "cut from" an unmatched
    bedroom's rectangle: flush against one of that bedroom's sides,
    with the bathroom's width or height forced to exactly equal the
    bedroom's corresponding dimension -- as if the bathroom were
    partitioned off from the bedroom's own footprint.

    The matching dimension is forced directly (not found among
    bath_size's own factor pairs) -- bathroom is typically much
    smaller than bedroom (a 40% size ratio is standard), so a factor
    pair of bath_size that happens to equal one of bedroom's own
    dimensions is mathematically rare (e.g. bath_size=2 only forms a
    1x2 rectangle, which essentially never equals a bedroom's width of
    6-10). Forcing the shared dimension directly and computing the
    other from the target area (rounding up, so the bathroom is never
    smaller than requested) means a match is found whenever the
    bedroom has ANY available flush space, not only in the rare case
    where the sizes happen to divide evenly.

    Returns (footprint, matched_bed_seed) if a matching, available
    placement was found, else (None, None) -- the caller falls back to
    ordinary bed-adjacent placement in that case.
    """
    available = set(available_positions)
    bath_cells_so_far = {p for p, rt in assignment.items() if rt == "BATH"}

    def touches_another_bath(footprint):
        fp_set = set(footprint)
        for (r, c) in footprint:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor = (r + dr, c + dc)
                if neighbor in bath_cells_so_far and neighbor not in fp_set:
                    return True
        return False

    def try_bedroom(bed_seed):
        bed_cells = _room_footprint_at(assignment, bed_seed, "BED")
        bed_w, bed_h = _rectangle_dimensions(bed_cells)
        if bed_w * bed_h != len(bed_cells):
            return None
        bed_rows = sorted({r for r, c in bed_cells})
        bed_cols = sorted({c for r, c in bed_cells})
        top, bottom = bed_rows[0], bed_rows[-1]
        left, right = bed_cols[0], bed_cols[-1]

        for shared_dim, other_dim, flush_above_below in ((bed_w, bed_h, True), (bed_h, bed_w, False)):
            bath_other = max(1, math.ceil(bath_size / shared_dim))
            actual_area = shared_dim * bath_other
            if actual_area > bath_size * 2:
                # Matching this bedroom's dimension would make the
                # bathroom's actual footprint more than double its
                # budgeted size (e.g. a wide bedroom forcing a small
                # bathroom's area up several-fold) -- that extra area
                # isn't accounted for anywhere else, and consuming it
                # can starve later rooms of space that was budgeted
                # for them, verified directly to cause an outright
                # "ran out of available subgrids" failure. Skip this
                # bedroom/orientation rather than accept an
                # unboundedly oversized bathroom.
                continue
            if flush_above_below:
                ow, oh = shared_dim, bath_other
                placements = [
                    [(top - oh + i, left + j) for i in range(oh) for j in range(ow)],
                    [(bottom + 1 + i, left + j) for i in range(oh) for j in range(ow)],
                ]
            else:
                ow, oh = bath_other, shared_dim
                placements = [
                    [(top + i, left - ow + j) for i in range(oh) for j in range(ow)],
                    [(top + i, right + 1 + j) for i in range(oh) for j in range(ow)],
                ]
            for cells in placements:
                if all(cell in available for cell in cells) and not touches_another_bath(cells):
                    return cells
        return None

    # Pass 1: prefer a bedroom not already matched to another bathroom.
    for bed_seed in bed_seed_positions:
        if bed_seed in used_bedrooms:
            continue
        cells = try_bedroom(bed_seed)
        if cells is not None:
            return cells, bed_seed

    # Pass 2: some bedroom's every side may be blocked while a
    # DIFFERENT, already-matched bedroom still has a free side left
    # (e.g. one bedroom is boxed in on all four sides by other rooms,
    # while another has two free sides and only one bathroom claimed
    # so far) -- multiple bathrooms sharing one bedroom, each on a
    # different side, is still a valid width-matched, adjacent
    # ensuite arrangement, and strictly better than falling back to
    # plain non-matching adjacency.
    for bed_seed in bed_seed_positions:
        cells = try_bedroom(bed_seed)
        if cells is not None:
            return cells, bed_seed

    return None, None


def _pick_spaced_position(candidates, already_placed):
    """Among candidate positions, pick the one maximizing the minimum
    Chebyshev distance to any already-placed position of the same room
    type (so same-type rooms spread out rather than cluster). If none
    are placed yet for this type, just returns the first candidate."""
    if not already_placed:
        return candidates[0]

    def min_distance(pos):
        return min(max(abs(pos[0] - p[0]), abs(pos[1] - p[1])) for p in already_placed)

    return max(candidates, key=min_distance)


def count_actual_room_instances(tile_id_grid, tileset):
    """Post-generation sanity check: counts distinct room instances
    (contiguous same-room_type cell groups) actually present in a
    generated grid, using the same connected-component logic as
    visualize.py's room merging. Returns {room_type: count}."""
    import sys
    import os
    sys.path.insert(0, os.path.dirname(__file__))
    from graph_utils import find_room_components

    _, components = find_room_components(tile_id_grid, tileset)
    counts = {}
    for comp_id, members in components.items():
        r0, c0 = members[0]
        room_type = tileset.tiles[tile_id_grid[r0][c0]].room_type
        counts[room_type] = counts.get(room_type, 0) + 1
    return counts


def _macro_components(cells):
    """4-connected components of a set of (row, col) macro cells."""
    remaining = set(cells)
    comps = []
    while remaining:
        start = remaining.pop()
        comp = {start}
        stack = [start]
        while stack:
            r, c = stack.pop()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (r + dr, c + dc)
                if nb in remaining:
                    remaining.remove(nb)
                    comp.add(nb)
                    stack.append(nb)
        comps.append(comp)
    return comps


def score_macro_plan(plan, A, B, room_counts, room_sizes, target_corridor_share=0.10,
                     max_liv_share_with_balcony=0.30, compat=None):
    """Score a macro room plan against the layout rules. LOWER IS BETTER.

    The greedy planner places rooms one at a time and silently accepts
    whatever it ends up with -- verified directly: a kitchen planned at
    16 cells came out at 12, 12 and 1 cell across three seeds, and
    kitchens regularly wrapped through the gaps between bedroom/bathroom
    suites, touching them. Generating many cheap candidates and scoring
    them against the actual rules is far more dependable than hoping the
    greedy placement lands on a good arrangement.
    """
    cells_by_type = {}
    for pos, rt in plan.items():
        cells_by_type.setdefault(rt, set()).add(pos)

    def nbrs(p):
        r, c = p
        return ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))

    def nbrs8(p):
        r, c = p
        return tuple((r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0))

    total_cells = A * B
    penalty = 0.0

    # 1. Fulfilment: rooms must actually receive the space they were
    #    sized for (a truncated kitchen/bedroom is the single worst
    #    outcome -- the leftover space silently becomes corridor).
    for rt in ("BED", "BATH", "KIT", "LIV", "BALC"):
        want_each = room_sizes.get(rt, 1)
        count = room_counts.get(rt, 0)
        if count <= 0:
            continue
        comps = _macro_components(cells_by_type.get(rt, set()))
        got_total = sum(len(c) for c in comps)
        penalty += 6.0 * max(0, count * want_each - got_total)
        # Two rooms of the same type touching merge into one at the
        # tile level and break the exact count (verified: bathroom total
        # came out 6 instead of 7), so a merged pair is effectively ruled
        # out whenever any candidate keeps the rooms apart.
        penalty += 1000.0 * max(0, count - len(comps))
        # A room split into extra pieces is just as wrong a count.
        penalty += 1000.0 * max(0, len(comps) - count)
        if rt in ("BED", "KIT", "BALC"):
            for comp in comps:
                floor_size = 0.8 * want_each
                if len(comp) < floor_size:
                    penalty += 6.0 * (floor_size - len(comp))

    # 2. Kitchen: a single clean zone, on the border, never touching
    #    bedrooms/bathrooms (or living room), ideally in a corner and
    #    far from the living room.
    kit = cells_by_type.get("KIT", set())
    if kit:
        bed_bath = cells_by_type.get("BED", set()) | cells_by_type.get("BATH", set())
        liv = cells_by_type.get("LIV", set())
        contacts_bb = sum(1 for p in kit for nb in nbrs8(p) if nb in bed_bath)
        contacts_liv = sum(1 for p in kit for nb in nbrs8(p) if nb in liv)
        penalty += 8.0 * contacts_bb + 40.0 * contacts_liv
        rows_ = [r for r, c in kit]
        cols_ = [c for r, c in kit]
        bbox = (max(rows_) - min(rows_) + 1) * (max(cols_) - min(cols_) + 1)
        penalty += 12.0 * (1.0 - len(kit) / bbox)
        penalty += 15.0 * max(0, len(_macro_components(kit)) - 1)
        on_border = lambda p: p[0] in (0, A - 1) or p[1] in (0, B - 1)
        if not any(on_border(p) for p in kit):
            penalty += 30.0
        if not any((p[0] in (0, A - 1)) and (p[1] in (0, B - 1)) for p in kit):
            penalty += 3.0
        if liv:
            kr = sum(rows_) / len(kit)
            kc = sum(cols_) / len(kit)
            lr = sum(r for r, c in liv) / len(liv)
            lc = sum(c for r, c in liv) / len(liv)
            penalty += 4.0 * (1.0 - math.hypot(kr - lr, kc - lc) / math.hypot(A, B))

    # 3. Every bathroom must sit against a bedroom (ensuite) whenever
    #    there are enough bedrooms to go around.
    if 0 < room_counts.get("BATH", 0) <= room_counts.get("BED", 0):
        bed = cells_by_type.get("BED", set())
        for comp in _macro_components(cells_by_type.get("BATH", set())):
            if not any(nb in bed for p in comp for nb in nbrs(p)):
                penalty += 20.0

    # 3b. Every bathroom is one solid rectangle, all bathrooms have the
    #     same dimensions, and each lines up with a full side of a
    #     bedroom (the "suite" shape).
    bath_comps = _macro_components(cells_by_type.get("BATH", set()))
    bed_comps = _macro_components(cells_by_type.get("BED", set()))
    if bath_comps:
        boxes = [_macro_bbox(c) for c in bath_comps]
        dims = [tuple(sorted((b[1] - b[0] + 1, b[3] - b[2] + 1))) for b in boxes]
        common = max(dims.count(d) for d in set(dims))
        penalty += 15.0 * (len(dims) - common)
        penalty += 15.0 * sum(1 for c in bath_comps if not _bbox_is_full(c))
        if bed_comps and len(bath_comps) <= 2 * len(bed_comps):
            bed_boxes = [_macro_bbox(c) for c in bed_comps]
            for b in boxes:
                if not any(_macro_flush(b, bb) for bb in bed_boxes):
                    penalty += 20.0

    # 3a'. Balconies prefer solid rectangles.
    for comp in _macro_components(cells_by_type.get("BALC", set())):
        if not _bbox_is_full(comp):
            penalty += 12.0

    # 3a. Bedrooms are solid rectangles.
    for comp in bed_comps:
        if not _bbox_is_full(comp):
            penalty += 20.0

    # 3b'. A bathroom touches only its bedroom, other bathrooms and
    #      corridor: never the living room, kitchen, balcony or stairs.
    for p in cells_by_type.get("BATH", set()):
        for n in nbrs8(p):
            if n in plan and plan[n] not in ("BED", "BATH", "CORRIDOR", "CORRIDOR_ENTRANCE"):
                penalty += 30.0

    # Living room / balcony contact (see FORBID_LIV_BALC_CONTACT).
    if FORBID_LIV_BALC_CONTACT:
        for p in cells_by_type.get("LIV", set()):
            for n in nbrs8(p):
                if plan.get(n) == "BALC":
                    penalty += 30.0

    # 3b''. A bedroom never touches the living room.
    for p in cells_by_type.get("BED", set()):
        for n in nbrs8(p):
            if plan.get(n) == "LIV":
                penalty += 30.0

    # 3c. A staircase touches corridor only.
    for p in cells_by_type.get("STAIR", set()):
        for n in nbrs(p):
            if n in plan and plan[n] not in ("STAIR", "CORRIDOR", "CORRIDOR_ENTRANCE"):
                penalty += 40.0

    # 4. Balconies belong on the exterior edge.
    for p in cells_by_type.get("BALC", set()):
        depth = min(p[0], A - 1 - p[0], p[1], B - 1 - p[1])
        if depth > 0:
            penalty += 4.0 * depth

    # 5. Living room share cap on floors with balconies (upper floors).
    if room_counts.get("BALC", 0) > 0:
        liv_n = len(cells_by_type.get("LIV", set()))
        cap = max_liv_share_with_balcony * total_cells
        if liv_n > cap:
            penalty += 4.0 * (liv_n - cap)

    # 6. Corridor share close to target, and corridor must be one
    #    connected network.
    corridor = cells_by_type.get("CORRIDOR", set()) | cells_by_type.get("CORRIDOR_ENTRANCE", set())
    penalty += 25.0 * abs(len(corridor) / total_cells - target_corridor_share)
    # Spare corridor beyond what the trim can later give back to rooms.
    penalty += 120.0 * max(0.0, len(corridor) / total_cells - 0.18)
    penalty += 25.0 * max(0, len(_macro_components(corridor)) - 1)

    # 6b. The living room must be one solid rectangle, not wrapped
    #     around other rooms, and it belongs on the building edge.
    for comp in _macro_components(cells_by_type.get("LIV", set())):
        if not _bbox_is_full(comp):
            penalty += 30.0
        if not any(p[0] in (0, A - 1) or p[1] in (0, B - 1) for p in comp):
            penalty += 25.0

    # 7. Bedrooms should be reasonably proportioned.
    for comp in _macro_components(cells_by_type.get("BED", set())):
        rows_ = [r for r, c in comp]
        cols_ = [c for r, c in comp]
        h = max(rows_) - min(rows_) + 1
        w = max(cols_) - min(cols_) + 1
        ar = min(h, w) / max(h, w)
        if ar < 0.5:
            penalty += 12.0 * (0.5 - ar)

    # 9. Seams between room types that are not allowed to share a door
    #    (per the tileset's layer-2 matrix). VERIFIED to predict
    #    tile-level failure: the exterior solver picks door edges
    #    freely toward not-yet-generated neighbours, and when that
    #    neighbour's type can't take a door it dead-ends and
    #    backtracks. Balcony floors with 6+ such seams solved 0 of 8
    #    times; with 3 or fewer, about 2 of 3. Balcony and stair are
    #    the pickiest types, so this also keeps a balcony against
    #    bedroom/living/corridor and a stair against corridor/living.
    if compat is not None:
        short = {"CORRIDOR": "COR", "CORRIDOR_ENTRANCE": "ENT"}
        incompatible_seams = 0
        for (r, c), rt in plan.items():
            for dr, dc in ((1, 0), (0, 1)):
                other = plan.get((r + dr, c + dc))
                if other is None:
                    continue
                a, b = short.get(rt, rt), short.get(other, other)
                if a != b and not (compat(a, b) and compat(b, a)):
                    incompatible_seams += 1
        penalty += 10.0 * incompatible_seams

    # 8. Every bedroom and the kitchen should touch the corridor
    #    network (that's how they connect to the rest of the floor).
    for rt in ("BED", "KIT"):
        for comp in _macro_components(cells_by_type.get(rt, set())):
            if not any(nb in corridor for p in comp for nb in nbrs(p)):
                penalty += 6.0

    return penalty


# When True, the living room may not touch a balcony (even diagonally).
# Needed when balconies do not take part in the tile-boundary ownership
# rule (see nwfc._NO_OWNERSHIP), otherwise a balcony could take a line
# from the living room and leave it non-rectangular.
FORBID_LIV_BALC_CONTACT = True


_OUTRANKS_BED = ("LIV", "KIT", "BATH")   # zones that take a shared tile line from a bedroom (nwfc._LINE_PRIORITY)


def _bedroom_tile_dims(plan):
    """(rows, columns) in finished tiles of every bedroom in a macro plan. A bedroom of
    h x w subgrids is (3h+1) x (3w+1) tiles, minus one tile row/column on each side where a
    bathroom (or kitchen, living room) sits against it, because that zone owns the shared line."""
    for bed in _macro_components({p for p, t in plan.items() if t == "BED"}):
        r0, r1, c0, c1 = _macro_bbox(bed)
        lost = lambda cells: int(any(plan.get(q) in _OUTRANKS_BED for q in cells))
        yield (3 * (r1 - r0 + 1) + 1 - lost((r0 - 1, c) for c in range(c0, c1 + 1)) - lost((r1 + 1, c) for c in range(c0, c1 + 1)),
               3 * (c1 - c0 + 1) + 1 - lost((r, c0 - 1) for r in range(r0, r1 + 1)) - lost((r, c1 + 1) for r in range(r0, r1 + 1)))


def _bedroom_ratios_ok(plan):
    """True if every bedroom will come out with a long:short ratio within
    dense_placement.BEDROOM_RATIO_MIN..MAX in finished tiles."""
    from dense_placement import bedroom_ratio_ok
    return all(bedroom_ratio_ok(rows, cols) for rows, cols in _bedroom_tile_dims(plan))


def _plan_is_clean(plan, A=None, B=None):
    """True if the plan meets the hard layout rules: living room is a
    solid rectangle on the building edge, the corridor is one connected
    piece, a staircase touches corridor only, a bathroom touches only
    bedrooms/bathrooms/corridor, the kitchen touches no bedroom,
    bathroom or living room, and bathrooms are all the same size and
    flush against a full side of a bedroom (when there are enough
    bedrooms to pair with)."""
    # Diagonal contact counts too: where four subgrids meet, the corner
    # tile goes to the highest-priority zone (see nwfc._LINE_PRIORITY), so
    # a diagonal contact at plan level is a real edge contact in tiles.
    nb4 = lambda p: tuple((p[0] + dr, p[1] + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0))
    liv = _macro_components({p for p, t in plan.items() if t == "LIV"})
    cor = _macro_components({p for p, t in plan.items() if t in ("CORRIDOR", "CORRIDOR_ENTRANCE")})
    on_edge = all(any(p[0] in (0, A - 1) or p[1] in (0, B - 1) for p in c) for c in liv) if A and B else True
    if not (all(_bbox_is_full(c) for c in liv) and len(cor) <= 1 and on_edge):
        return False
    if not _stairs_touch_only_corridor(plan):
        return False
    for p, t in plan.items():
        if t == "BATH" and any(plan.get(n) not in (None, "BED", "BATH", "CORRIDOR", "CORRIDOR_ENTRANCE") for n in nb4(p)):
            return False
        if t == "KIT" and any(plan.get(n) in ("BED", "BATH", "LIV") for n in nb4(p)):
            return False
        # A bedroom never touches the living room: the living room would
        # take the shared boundary line and leave the bedroom a tile row
        # shorter than the bathroom beside it (breaking the flush suite).
        if t == "BED" and any(plan.get(n) == "LIV" for n in nb4(p)):
            return False
        if FORBID_LIV_BALC_CONTACT and t == "LIV" and any(plan.get(n) == "BALC" for n in nb4(p)):
            return False
    baths = _macro_components({p for p, t in plan.items() if t == "BATH"})
    beds = _macro_components({p for p, t in plan.items() if t == "BED"})
    if not all(_bbox_is_full(c) for c in beds):
        return False
    # A bedroom may only touch bathrooms that line up with a full side of
    # it. A bathroom touching it any other way (e.g. along its top) would
    # take that boundary row from it and break the flush suite.
    for bed in beds:
        bed_box = _macro_bbox(bed)
        for bath in baths:
            if any(n in bath for q in bed for n in nb4(q)) and not _macro_flush(bed_box, _macro_bbox(bath)):
                return False
    if baths:
        boxes = [_macro_bbox(c) for c in baths]
        dims = {tuple(sorted((b[1] - b[0] + 1, b[3] - b[2] + 1))) for b in boxes}
        if len(dims) > 1 or not all(_bbox_is_full(c) for c in baths):
            return False
        if beds and len(baths) <= 2 * len(beds):
            bed_boxes = [_macro_bbox(c) for c in beds]
            if not all(any(_macro_flush(b, bb) for bb in bed_boxes) for b in boxes):
                return False
    return _bedroom_ratios_ok(plan)


def _plan_counts_match(plan, room_counts) -> bool:
    """True if the plan has exactly the requested number of separate bedrooms,
    bathrooms, kitchens, living rooms and balconies (a room split into extra
    pieces, or two rooms touching, both fail this)."""
    for rt in ("BED", "BATH", "KIT", "LIV", "BALC"):
        n = len(_macro_components({p for p, t in plan.items() if t == rt}))
        if n != room_counts.get(rt, 0):
            return False
    return True


def _bbox_is_full(cells):
    """True if `cells` exactly fill their bounding box (a solid rectangle)."""
    rows_ = [r for r, c in cells]
    cols_ = [c for r, c in cells]
    return len(cells) == (max(rows_) - min(rows_) + 1) * (max(cols_) - min(cols_) + 1)


def _regularize_living_room(plan, A, B, sizes, compat=None):
    """Return a copy of `plan` whose living room is a solid rectangle and
    placed so the corridor stays in one piece.

    The planner places the living room after the bedroom/bathroom
    blocks, so in dense plans it fills whatever space is left between
    them: crosses and L-shapes that also do the corridor's job. This
    picks the best rectangle inside (living room + plain corridor cells)
    and turns the rest of the old living footprint into corridor, so
    the arms of the old shape become real hallways. A rectangle is only
    chosen if every bedroom/kitchen still touches the corridor network,
    the entrance still touches the living room, and the corridor does
    not break into more pieces than it needs to. If no rectangle
    qualifies the plan is returned unchanged (and scores badly).
    """
    liv_comps = _macro_components({p for p, t in plan.items() if t == "LIV"})
    short = {"CORRIDOR": "COR", "CORRIDOR_ENTRANCE": "ENT"}
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    plan = dict(plan)
    for comp in liv_comps:
        plain_cor = {p for p, t in plan.items() if t == "CORRIDOR"}
        region = comp | plain_cor
        # The sizing code lets the living room soak up spare padding
        # (e.g. 29 cells on a 9x9 grid), which no sensible rectangle can
        # match; cap what we aim for (30% of the floor) and let the rest be hallway.
        target = min(sizes.get("LIV", len(comp)), max(4, int(0.30 * A * B)))
        lo, hi = max(2, (target * 2) // 5), target + 3
        best, best_cost = None, None
        ctx = _living_context(plan)
        if _bbox_is_full(comp) and len(comp) <= hi:
            best = set(comp)
            best_cost = _living_candidate_cost(plan, A, B, comp, best, target, short, nb4, compat, ctx)
        for min_aspect in (0.3, 0.2, 0.1):
            for r0 in range(A):
                for c0 in range(B):
                    if (r0, c0) not in region:
                        continue
                    for h in range(1, A - r0 + 1):
                        if h * 1 > hi:
                            break
                        for w in range(1, B - c0 + 1):
                            if h * w > hi:
                                break
                            if not all((r0 + i, c0 + w - 1) in region for i in range(h)):
                                break
                            area = h * w
                            if area < lo or min(h, w) / max(h, w) < min_aspect:
                                continue
                            rect = {(r0 + i, c0 + j) for i in range(h) for j in range(w)}
                            if not (rect & comp):
                                continue
                            cost = _living_candidate_cost(plan, A, B, comp, rect, target, short, nb4, compat, ctx, best_cost)
                            if best_cost is None or cost < best_cost:
                                best, best_cost = rect, cost
            if best is not None:
                break
        if best is None:
            continue
        for p in comp:
            plan[p] = "CORRIDOR"
        for p in best:
            plan[p] = "LIV"
    return plan


def _macro_bbox(cells):
    rows_ = [r for r, c in cells]
    cols_ = [c for r, c in cells]
    return min(rows_), max(rows_), min(cols_), max(cols_)


def _macro_flush(a, b):
    """True if bounding boxes a and b sit side by side sharing one full
    side (same extent along the shared edge, no gap)."""
    ar0, ar1, ac0, ac1 = a
    br0, br1, bc0, bc1 = b
    if (ar0, ar1) == (br0, br1) and (ac1 + 1 == bc0 or bc1 + 1 == ac0):
        return True
    return (ac0, ac1) == (bc0, bc1) and (ar1 + 1 == br0 or br1 + 1 == ar0)


def _stairs_touch_only_corridor(plan):
    """True if every neighbour of a staircase cell is corridor (or more
    staircase)."""
    for p, t in plan.items():
        if t != "STAIR":
            continue
        for n in ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1)):
            if n in plan and plan[n] not in ("STAIR", "CORRIDOR", "CORRIDOR_ENTRANCE"):
                return False
    return True


def _rooms_have_access(plan):
    """True if every bedroom/kitchen touches the corridor network and
    every staircase touches the corridor or living room."""
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    cor = {p for p, t in plan.items() if t in ("CORRIDOR", "CORRIDOR_ENTRANCE")}
    for rt in ("BED", "KIT"):
        for comp in _macro_components({p for p, t in plan.items() if t == rt}):
            if not any(n in cor for p in comp for n in nb4(p)):
                return False
    for comp in _macro_components({p for p, t in plan.items() if t == "STAIR"}):
        if not any(n in cor for p in comp for n in nb4(p)):
            return False
    return _stairs_touch_only_corridor(plan)


def _expand_living_into_surplus(plan, A, B):
    """Return a copy of `plan` where the living room has grown into
    surplus corridor: corridor cells beside it that touch no other room.

    Those cells are hallway that leads nowhere, so they inflate the
    corridor share. The living room takes a whole strip of them at a
    time so it stays a rectangle, and only if the corridor stays in one
    piece, every room keeps its corridor access, and the living room
    stays under 30% of the floor.
    """
    comps = _macro_components({p for p, t in plan.items() if t == "LIV"})
    if len(comps) != 1 or not _bbox_is_full(comps[0]):
        return plan
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    plan = dict(plan)
    cap = int(LIVING_MAX_SHARE * A * B)

    def surplus(p):
        return plan.get(p) == "CORRIDOR" and all(
            plan.get(n) in (None, "CORRIDOR", "CORRIDOR_ENTRANCE", "LIV") for n in nb4(p))

    def n_corridor_pieces():
        return len(_macro_components({p for p, t in plan.items() if t in ("CORRIDOR", "CORRIDOR_ENTRANCE")}))

    for _ in range(A + B):
        liv = {p for p, t in plan.items() if t == "LIV"}
        r0, r1 = min(r for r, c in liv), max(r for r, c in liv)
        c0, c1 = min(c for r, c in liv), max(c for r, c in liv)
        strips = [
            [(r0 - 1, c) for c in range(c0, c1 + 1)],
            [(r1 + 1, c) for c in range(c0, c1 + 1)],
            [(r, c0 - 1) for r in range(r0, r1 + 1)],
            [(r, c1 + 1) for r in range(r0, r1 + 1)],
        ]
        pieces_before = n_corridor_pieces()
        grown = False
        for strip in sorted(strips, key=len, reverse=True):
            if len(liv) + len(strip) > cap or not all(surplus(c) for c in strip):
                continue
            for c in strip:
                plan[c] = "LIV"
            if n_corridor_pieces() <= pieces_before and _rooms_have_access(plan):
                grown = True
                break
            for c in strip:
                plan[c] = "CORRIDOR"
        if not grown:
            break
    return plan


def _absorb_corridor_pockets(plan, A, B):
    """Return a copy of `plan` where corridor pieces cut off from the
    main corridor network are merged into a neighbouring room.

    A cut-off piece is useless as a corridor, and it is what makes the
    corridor look fragmented. A piece is given to an adjacent bedroom,
    balcony or living room only when the result stays a clean rectangle
    (any shape for a balcony strip), it would not merge two separate
    rooms of the same type, and no bedroom/kitchen/stair loses its only
    corridor contact. Pieces that cannot be absorbed are left alone.
    """
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    plan = dict(plan)

    def corridor_cells():
        return {p for p, t in plan.items() if t in ("CORRIDOR", "CORRIDOR_ENTRANCE")}

    def access_ok(cor):
        liv = {p for p, t in plan.items() if t == "LIV"}
        for rt in ("BED", "KIT"):
            for comp in _macro_components({p for p, t in plan.items() if t == rt}):
                if not any(n in cor for p in comp for n in nb4(p)):
                    return False
        for comp in _macro_components({p for p, t in plan.items() if t == "STAIR"}):
            if not any(n in cor or n in liv for p in comp for n in nb4(p)):
                return False
        return True

    for _ in range(8):
        comps = _macro_components(corridor_cells())
        if len(comps) <= 1:
            break
        comps.sort(key=lambda c: (any(plan[p] == "CORRIDOR_ENTRANCE" for p in c), len(c)), reverse=True)
        changed = False
        for pocket in comps[1:]:
            options = []
            # A stub beside the kitchen (or a staircase) is its corridor ring;
            # handing it to another room would put that room against it.
            if any(plan.get(n) in ("KIT", "STAIR") for p in pocket for n in nb4(p)):
                continue
            for rt in ("BALC", "BED", "LIV"):
                touching = [c for c in _macro_components({p for p, t in plan.items() if t == rt})
                            if any(n in c for p in pocket for n in nb4(p))]
                if len(touching) != 1:
                    continue
                merged = touching[0] | pocket
                if not _bbox_is_full(merged):
                    continue
                # Balconies stay on the building edge.
                if rt == "BALC" and not all(q[0] in (0, A - 1) or q[1] in (0, B - 1) for q in pocket):
                    continue
                options.append((rt, len(merged)))
            for rt, _size in sorted(options, key=lambda o: o[1]):
                saved = {p: plan[p] for p in pocket}
                for p in pocket:
                    plan[p] = rt
                if access_ok(corridor_cells()):
                    changed = True
                    break
                plan.update(saved)
            if changed:
                break
        if not changed:
            break
    return plan


def _living_context(plan):
    """Parts of `plan` that do not change between living-room candidates."""
    cells = lambda *ts: {p for p, t in plan.items() if t in ts}
    return {
        "cor": cells("CORRIDOR", "CORRIDOR_ENTRANCE"), "liv": cells("LIV"),
        "ent": [p for p, t in plan.items() if t == "CORRIDOR_ENTRANCE"][:1],
        "groups": [(rt, _macro_components(cells(rt))) for rt in ("BED", "KIT", "STAIR")],
        "stairs": cells("STAIR"),
    }


def _living_candidate_cost(plan, A, B, old_comp, rect, target, short, nb4, compat, ctx=None, bound=None):
    """Cost (lower is better) of replacing living footprint `old_comp`
    with the solid rectangle `rect`; see _regularize_living_room.

    `ctx` is _living_context(plan). With `bound`, returns early (some value
    >= bound) once the cost cannot beat it."""
    ctx = ctx or _living_context(plan)
    cost = 3.0 * abs(len(rect) - target)
    if bound is not None and cost >= bound:
        return cost
    # the plan with old_comp turned to corridor and rect to living, without copying it
    kind = lambda p: "LIV" if p in rect else ("CORRIDOR" if p in old_comp else plan.get(p))
    cor = (ctx["cor"] | old_comp) - rect
    liv = (ctx["liv"] - old_comp) | rect
    cost += 40.0 * max(0, len(_macro_components(cor)) - 1)
    # The living room belongs on the building edge. If the entrance does
    # not touch it, the corridor (kept in one piece above) links them.
    if not any(p[0] in (0, A - 1) or p[1] in (0, B - 1) for p in rect):
        cost += 25.0
    for e in ctx["ent"]:
        if not any(n in liv for n in nb4(e)):
            cost += 2.0
    if not any(n in cor for p in rect for n in nb4(p)):
        cost += 20.0
    for rt, comps in ctx["groups"]:
        for comp in comps:
            if not any(n in cor for p in comp for n in nb4(p)):
                cost += 6.0
    if any(kind(n) not in ("STAIR", "CORRIDOR", "CORRIDOR_ENTRANCE")
           for p in ctx["stairs"] for n in nb4(p) if n in plan):
        cost += 80.0
    for p in rect:
        for n in nb4(p):
            t = kind(n)
            if t is None or t == "LIV":
                continue
            if t in ("KIT", "BATH", "BED"):
                cost += 40.0
            elif compat is not None:
                a, b = short.get(t, t), "LIV"
                if not (compat(a, b) and compat(b, a)):
                    cost += 10.0
    return cost


# Corridor cap, as a share of the finished TILE grid (not the macro plan:
# rooms take the shared boundary lines in tiles, so the tile share is
# noticeably lower than the plan share). Spare corridor beyond it is given
# to rooms by _trim_corridor.
CORRIDOR_TRIM_TARGET = 0.18

# A floor's plan is accepted by the generator only if its tile-level corridor
# share is at most this. estimated_tile_corridor_share is exact (it applies the
# solver's own boundary-ownership rules), so this is the real cap: 24%.
CORRIDOR_ACCEPT_SHARE = 0.239

# How many of the best-scoring plans are trimmed (the lowest-corridor one wins).
TRIM_SHORTLIST = 12

# Share rules, as shares of the finished tile grid (estimated_tile_shares is exact):
# the kitchen is at most KITCHEN_MAX_SHARE, the bedrooms together at least
# BEDROOM_MIN_SHARE. Sizes aim a little inside both (the *_TARGET_* values).
KITCHEN_MAX_SHARE = 0.20
BEDROOM_MIN_SHARE = 0.25
BEDROOM_TARGET_SHARE = 0.27
KITCHEN_TARGET_SHARE = 0.17
LIVING_MAX_SHARE = 0.27
# The living room is planned at no less than this share of the floor (the validator's hard floor is lower):
# on a crowded floor with several balconies it could otherwise be squeezed to a few tiles. The accepted
# layouts measured 18-30%, and ordinary builds here run 12-27%.
LIVING_MIN_SHARE = 0.12
# No more than this many bedroom-bathroom suites along any one edge of the grid.
MAX_SUITES_PER_EDGE = 2
# Smallest grid the search considers: this many subgrids per bedroom, kitchen and living room.
GRID_CELLS_PER_MAIN_ROOM = 18


def _share_problems(plan, A, B, shares=None):
    """How many share rules the plan breaks: kitchen over its cap, bedrooms or the living room under their minimum."""
    shares = shares or estimated_tile_shares(plan, A, B)
    return (int(shares.get("KIT", 0.0) > KITCHEN_MAX_SHARE) + int("BED" in shares and shares["BED"] < BEDROOM_MIN_SHARE)
            + int("LIV" in shares and shares["LIV"] < LIVING_MIN_SHARE))


def _max_suites_on_an_edge(plan, A, B):
    """The most bedroom-bathroom suites (a bedroom with the bathrooms touching it) along one grid edge."""
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    baths = _macro_components({p for p, t in plan.items() if t == "BATH"})
    per_edge = [0, 0, 0, 0]
    for bed in _macro_components({p for p, t in plan.items() if t == "BED"}):
        cells = set(bed)
        for bath in baths:
            if any(n in bath for p in bed for n in nb4(p)):
                cells |= bath
        for i, hit in enumerate((any(r == 0 for r, _ in cells), any(r == A - 1 for r, _ in cells),
                                 any(c == 0 for _, c in cells), any(c == B - 1 for _, c in cells))):
            per_edge[i] += hit
    return max(per_edge)


def _baths_on_edge(plan, A, B):
    """True if every bathroom touches the building's outer edge (shorter pipe runs to the stack)."""
    return all(any(r in (0, A - 1) or c in (0, B - 1) for r, c in bath)
               for bath in _macro_components({p for p, t in plan.items() if t == "BATH"}))


def _balance_sizes(sizes, counts, A, B):
    """Planned room sizes that respect the share rules on an A x B grid: the
    bedrooms are the smallest proportion-valid rectangles that reach
    BEDROOM_TARGET_SHARE of the floor together (bathrooms keep their size, at
    most 40% of a bedroom), and the kitchen and living room are not planned
    larger than their caps allow."""
    import dense_placement
    n, out = A * B, dict(sizes)
    beds, baths = counts.get("BED", 0), counts.get("BATH", 0)
    if beds:
        # tile area of the bedrooms for a planned size: a room of h x w subgrids is
        # (3h+1) x (3w+1) tiles, less one column per bathroom beside it
        tiles = (3 * A + 1) * (3 * B + 1)
        n_with_bath = min(beds, baths)
        n_double = min(max(0, baths - beds), beds)
        per_kind = {2: n_double, 1: n_with_bath - n_double, 0: beds - n_with_bath}
        kinds = dense_placement.kinds_for(beds, baths)
        size = 1
        while size < n:
            dims = dense_placement.bed_dims(size, kinds)
            if sum(per_kind[k] * (3 * h + 1) * (3 * w + 1 - k) for k, (w, h) in dims.items()) >= BEDROOM_TARGET_SHARE * tiles:
                break
            size += 1
        out["BED"] = size
        out["BATH"] = max(1, min(out.get("BATH", 1), int(0.4 * size)))   # never more than 40% of a bedroom
    if counts.get("KIT", 0):
        out["KIT"] = max(2, min(out.get("KIT", 2), int(KITCHEN_TARGET_SHARE * n)))
    if counts.get("LIV", 0):
        out["LIV"] = min(out.get("LIV", 3), max(4, int(LIVING_MAX_SHARE * n)))
    return out

# The trim lets the kitchen grow to at most this multiple of the living room.
KITCHEN_TO_LIVING_MAX = 0.9
# ...and, only when the corridor is still over the target, to this multiple.
KITCHEN_TO_LIVING_STRETCH = 2.0


def estimated_tile_shares(plan: Dict[Tuple[int, int], str], A: int, B: int, C: int = 4) -> Dict[str, float]:
    """Share of the finished tile grid owned by each planned room type,
    estimated from a macro plan by applying exactly the solver's tile-boundary
    ownership (nwfc._owner_assignment): a tile on a shared boundary line or
    corner belongs to the highest-priority zone where the rules say so, and
    otherwise to the subgrid solved first (the top-left-most one). The plan
    must be in the orientation it will be solved in. Keys are plan types
    ("CORRIDOR" and "CORRIDOR_ENTRANCE" separately)."""
    from nwfc import _owner_assignment

    step = C - 1
    w = step - 1                       # tiles along a subgrid's side that are not on a shared line
    memo = {}
    counts = {}

    def add(covering, n):
        owner = memo.get(covering)
        if owner is None:
            owner = memo[covering] = _owner_assignment(covering[0], covering[1:])
        counts[owner] = counts.get(owner, 0) + n

    span = lambda i, n: range(max(0, i - 1), min(n - 1, i) + 1)   # subgrids meeting at line i
    for t in plan.values():            # interiors belong to their own subgrid
        counts[t] = counts.get(t, 0) + w * w
    for i in range(A + 1):             # horizontal lines
        for b in range(B):
            add(tuple(plan.get((a, b)) for a in span(i, A)), w)
    for j in range(B + 1):             # vertical lines
        for a in range(A):
            add(tuple(plan.get((a, b)) for b in span(j, B)), w)
    for i in range(A + 1):             # corners
        for j in range(B + 1):
            add(tuple(plan.get((a, b)) for a in span(i, A) for b in span(j, B)), 1)
    total = float((A * step + 1) * (B * step + 1))
    return {t: n / total for t, n in counts.items() if t is not None}


def estimated_tile_corridor_share(plan: Dict[Tuple[int, int], str], A: int, B: int, C: int = 4) -> float:
    """Share of the finished tile grid that will be corridor (see estimated_tile_shares)."""
    shares = estimated_tile_shares(plan, A, B, C)
    return shares.get("CORRIDOR", 0.0) + shares.get("CORRIDOR_ENTRANCE", 0.0)


def _trim_corridor(plan, A, B, target_share=None, kitchen_ratio=None):
    """Return a copy of `plan` where spare corridor cells are given to
    rooms until the corridor is at most `target_share` of the floor.

    Rooms grow by whole strips (so they stay solid rectangles): the
    kitchen up to about the living room's size, the living room up to 30%
    of the floor, balconies along the edge, and bedrooms widening away
    from their bathroom (so the bathroom stays flush). A strip is only
    taken when every layout rule still holds afterwards (_plan_is_clean),
    every bedroom/kitchen/staircase still has corridor access, no room
    merges with or splits from another, and the living room still touches
    the corridor. A plan that is not clean to begin with is left alone.
    """
    target_share = CORRIDOR_TRIM_TARGET if target_share is None else target_share
    kitchen_ratio = KITCHEN_TO_LIVING_MAX if kitchen_ratio is None else kitchen_ratio
    total = A * B
    cor_types = ("CORRIDOR", "CORRIDOR_ENTRANCE")

    def state(p):
        """(corridor within target, bedrooms short of their target share)"""
        sh = estimated_tile_shares(p, A, B)
        return (sh.get("CORRIDOR", 0.0) + sh.get("CORRIDOR_ENTRANCE", 0.0) <= target_share,
                "BED" in sh and sh["BED"] < BEDROOM_TARGET_SHARE)

    corridor_ok, beds_short = state(plan)
    if (corridor_ok and not beds_short) or not _plan_is_clean(plan, A, B):
        return plan
    plan = dict(plan)
    nb4 = lambda p: ((p[0] - 1, p[1]), (p[0] + 1, p[1]), (p[0], p[1] - 1), (p[0], p[1] + 1))
    types = ("BED", "BATH", "KIT", "LIV", "BALC")

    def comp_counts():
        return {rt: len(_macro_components({q for q, t in plan.items() if t == rt})) for rt in types}

    base_counts = comp_counts()
    has_balcony = base_counts.get("BALC", 0) > 0

    def cells_of(rt):
        return sum(1 for t in plan.values() if t == rt)

    def size_ok(rt, comp, strip):
        new_n = len(comp) + len(strip)
        r0, r1, c0, c1 = _macro_bbox(comp | set(strip))
        h, w = r1 - r0 + 1, c1 - c0 + 1
        aspect = min(h, w) / max(h, w)
        if rt == "LIV":
            # 30% on floors with balconies (balconies + living share the
            # outer rooms), 36% elsewhere.
            cap = LIVING_MAX_SHARE if has_balcony else 0.33
            return new_n <= int(cap * total) and aspect >= 0.3
        if rt == "KIT":
            liv = cells_of("LIV")
            return (new_n <= max(2, int(kitchen_ratio * liv) if liv else int(0.15 * total))
                    and new_n <= int(KITCHEN_TARGET_SHARE * total) and aspect >= 0.3)
        if rt == "BALC":
            return new_n <= int(0.16 * total)
        return new_n <= max(16, int(0.30 * total)) and aspect >= 0.4  # BED

    def strips_of(comp, depth=1):
        """Cells to add on each side of `comp`, 1..depth strips deep. A bedroom has to jump
        between proportion-valid shapes, which can take several strips at once."""
        r0, r1, c0, c1 = _macro_bbox(comp)
        out = []
        for d in range(1, depth + 1):
            out += [
                [(r, c) for r in range(r0 - d, r0) for c in range(c0, c1 + 1)],
                [(r, c) for r in range(r1 + 1, r1 + d + 1) for c in range(c0, c1 + 1)],
                [(r, c) for r in range(r0, r1 + 1) for c in range(c0 - d, c0)],
                [(r, c) for r in range(r0, r1 + 1) for c in range(c1 + 1, c1 + d + 1)],
            ]
        return out

    def valid_after():
        if comp_counts() != base_counts:
            return False
        if not _plan_is_clean(plan, A, B) or not _rooms_have_access(plan):
            return False
        liv = {q for q, t in plan.items() if t == "LIV"}
        cor = {q for q, t in plan.items() if t in cor_types}
        return not liv or any(n in cor for q in liv for n in nb4(q))

    def suite_move():
        """Grow every bedroom+bathroom suite by one row (all together, so
        all bathrooms stay the same size). Returns True if one was taken."""
        beds = _macro_components({q for q, t in plan.items() if t == "BED"})
        baths = _macro_components({q for q, t in plan.items() if t == "BATH"})
        suites = []
        for bed in beds:
            mine = [b for b in baths if any(n in bed for q in b for n in nb4(q))]
            if mine:
                suites.append(bed.union(*mine))
        if not suites:
            return False
        for direction, rows in itertools.product((-1, 1), (1, 2, 3)):
            strips = []
            for suite in suites:
                r0, r1, c0, c1 = _macro_bbox(suite)
                span = range(r0 - rows, r0) if direction < 0 else range(r1 + 1, r1 + rows + 1)
                strips.append([(row, c) for row in span for c in range(c0, c1 + 1)])
            flat = [c for st in strips for c in st]
            if len(set(flat)) != len(flat) or any(plan.get(c) != "CORRIDOR" for c in flat):
                continue
            saved = {}
            for suite, st in zip(suites, strips):
                r0, r1, _, _ = _macro_bbox(suite)
                for c in st:
                    # bed cells vs bath cells: take the type of the suite's edge row
                    saved[c] = plan[c]
                    plan[c] = plan[(r0 if direction < 0 else r1, c[1])]
            if valid_after() and sum(1 for q, t in plan.items() if t == "BED") <= max(16 * len(beds), int(0.5 * total)):
                return True
            plan.update(saved)
        return False

    for _ in range(80):
        moved = False
        if suite_move():
            moved = True
            corridor_ok, beds_short = state(plan)
            if corridor_ok and not beds_short:
                return plan
        # short of bedroom share: bedrooms grow first, and alone once the corridor is within target
        order = ("BED", "KIT", "LIV", "BALC") if beds_short else ("KIT", "LIV", "BALC", "BED")
        for rt in (("BED",) if corridor_ok and beds_short else order):
            best = None
            for comp in _macro_components({q for q, t in plan.items() if t == rt}):
                for strip in strips_of(comp, 3 if rt == "BED" else 1):
                    if not strip or any(plan.get(c) != "CORRIDOR" for c in strip):
                        continue
                    if not size_ok(rt, comp, strip):
                        continue
                    for c in strip:
                        plan[c] = rt
                    ok = valid_after()
                    for c in strip:
                        plan[c] = "CORRIDOR"
                    if ok and (best is None or len(strip) > len(best[1])):
                        best = (rt, strip)
            if best is not None:
                for c in best[1]:
                    plan[c] = best[0]
                moved = True
                corridor_ok, beds_short = state(plan)
                if corridor_ok and not beds_short:
                    return plan
        if not moved:
            break
    return plan


_ADAPTED_SIZE_CACHE = {}


def _plan_shortfalls(plan, room_counts, sizes):
    """{room_type: cells missing} for rooms that didn't receive the
    space they were planned for."""
    cells = {}
    for pos, rt in plan.items():
        cells[rt] = cells.get(rt, 0) + 1
    out = {}
    for rt in ("BED", "BATH", "KIT", "LIV", "BALC"):
        count = room_counts.get(rt, 0)
        if count <= 0:
            continue
        missing = count * sizes.get(rt, 1) - cells.get(rt, 0)
        if missing > 0:
            out[rt] = missing
    return out


def _adapt_sizes_to_fit(A, B, room_counts, sizes, kwargs, probe_seeds=16, max_rounds=14,
                        min_bed_size=6, min_fraction=0.5):
    """Shrink the flexible rooms' planned sizes until the planner can
    actually deliver them in this grid.

    The sizing formulas work from area percentages, but real placement
    also needs space for bedroom/bathroom suites' unavoidable gaps, the
    kitchen's corridor ring and the connecting corridor. Verified
    directly: kitchen 16 + living 17 planned for a floor whose free
    space (after three suites, ring and connecting corridor) holds
    about half of that -- so the living room was silently truncated to
    ~6 cells and the leftover became corridor. Probing the planner and
    trimming only what doesn't fit keeps every room at a size it can
    genuinely receive.
    """
    original = dict(sizes)
    cur = dict(sizes)
    for _ in range(max_rounds):
        shortfall_runs = []
        for i in range(probe_seeds):
            try:
                plan = plan_subgrid_assignment(A, B, room_counts, seed=1234567 + i * 7919,
                                               **{**kwargs, "room_sizes": cur, "suite_variety": False})
            except ValueError:
                continue
            shortfall_runs.append(_plan_shortfalls(plan, room_counts, cur))
        if shortfall_runs and any(not sf for sf in shortfall_runs):
            return cur
        if not shortfall_runs:
            agg = {rt: 1 for rt in ("KIT", "LIV", "BALC", "BED")}
        else:
            agg = {}
            for rt in ("BED", "BATH", "KIT", "LIV", "BALC"):
                vals = sorted(sf.get(rt, 0) for sf in shortfall_runs)
                agg[rt] = vals[len(vals) // 2]
        changed = False
        for rt in ("KIT", "LIV", "BALC"):
            if agg.get(rt, 0) > 0 and room_counts.get(rt, 0) > 0:
                floor_size = max(1, int(math.ceil(min_fraction * original.get(rt, 1))))
                new_size = max(floor_size, cur[rt] - max(1, int(round(0.12 * cur[rt]))))
                if new_size < cur[rt]:
                    cur[rt] = new_size
                    changed = True
        # Keep the user's kitchen/living rule while adapting: kitchen
        # and living room about the same size, living slightly larger.
        # Kitchen is reserved first (so it nearly always gets its full
        # size) which means only the living room tends to come up
        # short -- without this, adapting alone would leave the
        # kitchen much LARGER than the living room.
        if room_counts.get("KIT", 0) > 0 and room_counts.get("LIV", 0) > 0:
            max_kit = max(1, int(round(cur["LIV"] / 1.1)))
            if cur["KIT"] > max_kit:
                cur["KIT"] = max_kit
                changed = True
        if (agg.get("BED", 0) > 0 or agg.get("BATH", 0) > 0) and room_counts.get("BED", 0) > 0:
            new_bed = max(min_bed_size, cur.get("BED", 6) - 1)
            if new_bed < cur.get("BED", 6):
                cur["BED"] = new_bed
                cur["BATH"] = max(1, int(math.floor(new_bed * 0.40)))
                changed = True
        if not changed:
            break
    return cur


def plan_subgrid_assignment_best(A: int, B: int, room_counts: Dict[str, int], seed: Optional[int] = None,
                                 n_candidates: int = 40, max_search_factor: int = 3,
                                 **kwargs) -> Dict[Tuple[int, int], str]:
    """Generate several macro plans from derived seeds and return the
    best-scoring one (see score_macro_plan). Macro planning is cheap
    (a few ms per plan), so searching dozens of candidates costs far
    less than a single tile-level WFC solve, and it means the rules
    are checked against real outcomes instead of assumed.

    Planned sizes are first adapted (once, then cached) so every room
    is sized for space the planner can really give it.
    """
    compat = kwargs.pop("compat", None)
    # plain_only: the original search (plain packing only); grid choice uses it,
    # so which grids count as feasible does not depend on the layout variety
    plain_only = kwargs.pop("plain_only", False)
    # More bathrooms than bedrooms means double suites (a bathroom each side of a
    # bedroom): the widest units, and already tight against the corridor cap, so
    # they keep the plain packing.
    if room_counts.get("BATH", 0) > room_counts.get("BED", 0):
        plain_only = True
    mult = 1 if plain_only else 2
    base = seed if seed is not None else random.randint(0, 10_000_000)
    given_sizes = _balance_sizes(dict(kwargs.get("room_sizes") or ROOM_SIZE_SUBGRIDS), room_counts, A, B)
    forced_key = tuple(sorted((k, tuple(v)) for k, v in (kwargs.get("forced_positions") or {}).items()))
    cache_key = (A, B, tuple(sorted(room_counts.items())), tuple(sorted(given_sizes.items())), forced_key,
                 bool(kwargs.get("second_entrance_near_kitchen")))
    sizes = _ADAPTED_SIZE_CACHE.get(cache_key)
    if sizes is None:
        sizes = _adapt_sizes_to_fit(A, B, room_counts, given_sizes, kwargs, min_bed_size=given_sizes.get("BED", 6))
        _ADAPTED_SIZE_CACHE[cache_key] = sizes
    kwargs = {**kwargs, "room_sizes": sizes}
    corridor_target = kwargs.get("corridor_target")
    target_share = (corridor_target / (A * B)) if corridor_target else 0.10
    best, best_score, last_err = None, None, None
    best_clean = False
    shortlist = []
    i = -1
    # n_candidates plain-packed plans plus as many varied ones (interleaved).
    # Keep searching (up to 3x the usual candidates) while the best plan
    # so far still has a non-rectangular living room or a split corridor.
    while True:
        i += 1
        if i >= mult * n_candidates and (best_clean or i >= mult * max_search_factor * n_candidates):
            break
        s = (base * 1000003 + i * 7919) % 2_147_483_647
        try:
            # every other candidate keeps the plain compact packing, and the
            # extended search (no clean plan yet) uses only plain packing, so a
            # tight grid always has proven candidates besides the varied ones
            plan = plan_subgrid_assignment(A, B, room_counts, seed=s, suite_variety=(not plain_only and i % 2 == 0 and i < 2 * n_candidates), **kwargs)
        except ValueError as e:
            last_err = e
            continue
        plan = _regularize_living_room(plan, A, B, sizes, compat=compat)
        plan = _absorb_corridor_pockets(plan, A, B)
        plan = _expand_living_into_surplus(plan, A, B)
        sc = score_macro_plan(plan, A, B, room_counts, sizes, target_corridor_share=max(0.10, target_share),
                              compat=compat)
        shortlist.append((sc, i, plan))
        if best is None or sc < best_score:
            best, best_score = plan, sc
            best_clean = _plan_is_clean(plan, A, B)
    if best is None:
        raise last_err if last_err else ValueError("No feasible macro plan found")
    def trimmed_version(plan):
        trimmed = _trim_corridor(plan, A, B)
        if estimated_tile_corridor_share(trimmed, A, B) > CORRIDOR_TRIM_TARGET:
            # Still over the corridor target: the corridor cap outranks the
            # kitchen-about-the-size-of-the-living-room preference, so let
            # the kitchen grow past the living room (up to 2x) to use the
            # space.
            trimmed = _trim_corridor(trimmed, A, B, kitchen_ratio=KITCHEN_TO_LIVING_STRETCH)
        return trimmed

    # Trim the few best-scoring plans (clean ones first) and keep the one
    # with the least corridor: the best-scoring plan is not always the one
    # that trims best.
    shortlist.sort(key=lambda t: (not _plan_is_clean(t[2], A, B), t[0]))
    choices = []
    # the best few of each kind (varied / plain packing), so one kind cannot
    # crowd the other out of the shortlist
    shown = shortlist[:TRIM_SHORTLIST] if plain_only else []
    for kind in (() if plain_only else (0, 1)):
        shown += [t for t in shortlist if t[1] % 2 == kind][:TRIM_SHORTLIST]
    for sc, _, plan in shown:
        trimmed = trimmed_version(plan)
        shares = estimated_tile_shares(trimmed, A, B)
        corridor = shares.get("CORRIDOR", 0.0) + shares.get("CORRIDOR_ENTRANCE", 0.0)
        choices.append((not _plan_is_clean(trimmed, A, B), round(corridor, 3), sc, trimmed, _share_problems(trimmed, A, B, shares)))
    choices.sort(key=lambda t: t[:3])
    # Pick at random (by seed) so the same request does not always end on the
    # same layout: among every plan that is clean and under the corridor cap
    # (the cap is the requirement, not "as little corridor as possible"), or,
    # when none is, among those as clean as the best and within a point of its
    # corridor share.
    # Among the acceptable plans, those meeting the kitchen/bedroom share rules come
    # first, then those with every bathroom on the building edge, then those with at most
    # MAX_SUITES_PER_EDGE suites on any edge (each preference only narrows what is left).
    best_unclean, best_share = choices[0][0], choices[0][1]
    acceptable = [c for c in choices if not c[0] and c[1] <= CORRIDOR_ACCEPT_SHARE]
    if acceptable:
        fewest = min(c[4] for c in acceptable)
        eligible = [c for c in acceptable if c[4] == fewest]
        if not plain_only:   # the grid search's plain probes keep the original choice, so the cached grids stay valid
            eligible = [c for c in eligible if _baths_on_edge(c[3], A, B)] or eligible
        eligible = [c for c in eligible if _max_suites_on_an_edge(c[3], A, B) <= MAX_SUITES_PER_EDGE] or eligible
    else:
        eligible = [c for c in choices if c[0] == best_unclean and c[1] <= best_share + 0.01]
    # Upper floors: among the acceptable plans prefer the ones whose corridor lies over the floor below's
    # (preferred_positions["CORRIDOR"]), so the corridors form one network up the building. Only a choice
    # among plans that were already acceptable, so nothing the rules require is given up.
    hint = set((kwargs.get("preferred_positions") or {}).get("CORRIDOR", ()))
    if hint and len(eligible) > 1:
        def overlap(choice):
            cells = {pos for pos, kind in choice[3].items() if kind == "CORRIDOR"}
            return len(cells & hint) / max(1, len(cells | hint))
        best_overlap = max(overlap(c) for c in eligible)
        eligible = [c for c in eligible if overlap(c) >= best_overlap - 0.02]
    return random.Random(base).choice(eligible)[3]


_plan_best_unflipped = plan_subgrid_assignment_best


def _flip_cell(p, A, B, flip):
    return (A - 1 - p[0] if flip[0] else p[0], B - 1 - p[1] if flip[1] else p[1])


# Strict mode searches (n_candidates per plan, plans tried, searches without a clean plan before giving up) by
# effort level 1-3: a building's first attempt is cheap and later attempts search harder, so a dense floor
# that needs many tries gets them while ordinary buildings do not pay for them.
_STRICT_EFFORT = {1: (20, 2, 1), 2: (40, 6, 4), 3: (80, 10, 8)}


class PlanNotEligible(Exception):
    """No macro plan met every layout rule (clean, under the corridor cap, kitchen and bedroom shares)
    within the search: raised only in strict mode, so a caller can choose another stair position."""


def solve_zoned_with_exact_counts(tileset, A: int, B: int, C: int, room_counts: Dict[str, int],
                                   max_attempts: int = 30, enforce_layer2: bool = True, context_scorer=None,
                                   max_exterior_backtracks: int = 50, forced_positions=None,
                                   second_entrance_near_kitchen: bool = False,
                                   quality_search_time_budget: float = 6.0, verbose: bool = False,
                                   preferred_positions=None,
                                   flip: Optional[Tuple[bool, bool]] = None, strict: int = 0,
                                   ) -> Tuple[Optional[List[List[str]]], Dict[Tuple[int, int], str], int, bool]:
    """The recommended entry point for room-count-controlled generation.

    A single zoned generation attempt can occasionally miss the exact
    requested counts: the EXT safety-fallback included in every
    restricted candidate set (so an over-constrained corner degrades
    gracefully instead of crashing generation outright) can, in unlucky
    cases, consume an entire room-designated subgrid or split it into
    two disconnected pieces. Both are rare (observed in roughly 1 in 6
    successful generations during testing) but real. Rather than
    tolerating that or removing the safety valve (which would lower the
    overall generation success rate further), this retries with a fresh
    random subgrid assignment and generation attempt until the counts
    genuinely match, up to max_attempts.

    Returns (grid, plan, attempts_used, counts_matched). If counts never
    matched within max_attempts, returns the LAST attempt's grid/plan
    with counts_matched=False, so the caller still gets a usable (if
    imperfect) result rather than nothing.
    """
    import random as _random
    import time as _time
    from nwfc import solve_nwfc

    # `flip` = (mirror rows, mirror columns): plan in the canonical
    # orientation, then mirror the plan. Passing the same flip for every
    # floor of a building (multi_floor does) keeps the staircase aligned,
    # and gives each seed a different-looking layout of the same plan.
    flip = tuple(flip) if flip else (False, False)
    _real_best = _plan_best_unflipped

    def plan_subgrid_assignment_best(A_, B_, rc_, seed=None, forced_positions=None,
                                     preferred_positions=None, **kw):
        # (always defined: this name is local to the function)
        if flip == (False, False):
            return _real_best(A_, B_, rc_, seed=seed, forced_positions=forced_positions,
                              preferred_positions=preferred_positions, **kw)

        def mirror_positions(d):
            return {k: [_flip_cell(p, A_, B_, flip) for p in v] for k, v in d.items()} if d else d
        plan_ = _real_best(A_, B_, rc_, seed=seed, forced_positions=mirror_positions(forced_positions),
                           preferred_positions=mirror_positions(preferred_positions), **kw)
        return {_flip_cell(p, A_, B_, flip): t for p, t in plan_.items()}

    _, _, room_sizes, corridor_target = compute_room_sizes_and_grid(room_counts)
    # Re-validate against the ACTUAL (A, B) this function is being
    # called with -- compute_room_sizes_and_grid's corridor guarantee
    # was worked out against a grid size IT computed internally, which
    # can differ from the actual grid used here (verified directly:
    # multi-floor generation passes a grid shared/maxed across floors,
    # not necessarily what this floor's own room counts would size to
    # in isolation). Without this, the corridor cap can be silently
    # violated even though the isolated calculation looks correct.
    room_sizes, corridor_target = _recheck_corridor_for_actual_grid(room_counts, room_sizes, A, B)

    last_grid, last_plan = None, None
    best_matched_grid, best_matched_plan, best_matched_attempt = None, None, None
    best_matched_score = -1
    search_start = _time.time()
    clean_plans_unreachable = not ENFORCE_LAYOUT_RULES  # rules off: accept any valid plan
    share_search_failed = False
    for attempt in range(max_attempts):
        attempt_seed = _random.randint(0, 10_000_000)
        try:
            # Macro plans are cheap (~0.1s) next to a tile solve (~1s), so
            # throw away plans that are not clean (rectangular living room
            # on the edge, one connected corridor) and re-plan, rather than
            # spending a full solve on them. Keep the last one if no
            # clean plan turns up.
            # Macro plans are cheap (~0.1-0.3s) next to a tile solve (~1s),
            # so throw away plans that are not clean (see _plan_is_clean) or
            # that would leave more corridor than CORRIDOR_ACCEPT_SHARE of
            # the tile grid, and re-plan. If no such plan turns up, use the
            # best one seen (clean first, then least corridor). If no clean
            # plan exists on this grid at all (it can be too small for the
            # layout rules), stop insisting after the first search instead
            # of burning the whole time budget.
            choice = None
            clean_seen = False
            effort = _STRICT_EFFORT[min(3, int(strict) or 1)]
            for _replan in range(0 if clean_plans_unreachable else (2 if share_search_failed else (effort[1] if strict else 24))):
                plan = plan_subgrid_assignment_best(A, B, room_counts, seed=attempt_seed, forced_positions=forced_positions,
                                                compat=tileset.is_room_compatible,
                                                room_sizes=room_sizes, corridor_target=corridor_target,
                                                second_entrance_near_kitchen=second_entrance_near_kitchen,
                                                preferred_positions=preferred_positions,
                                                **({"n_candidates": effort[0], "max_search_factor": 1} if strict else {}))
                is_clean = _plan_is_clean(plan, A, B) and _plan_counts_match(plan, room_counts)
                shares = estimated_tile_shares(plan, A, B)
                share = shares.get("CORRIDOR", 0.0) + shares.get("CORRIDOR_ENTRANCE", 0.0)
                problems = _share_problems(plan, A, B, shares)
                rank = (not is_clean, share > CORRIDOR_ACCEPT_SHARE or problems > 0, share)
                if choice is None or rank < choice[0]:
                    choice = (rank, plan)
                # a plan breaking the kitchen/bedroom share rules is re-planned a few times, not endlessly
                if is_clean and share <= CORRIDOR_ACCEPT_SHARE and (problems == 0 or _replan >= 3):
                    break
                clean_seen = clean_seen or is_clean
                if not clean_seen and _replan >= (effort[2] if strict else 1):
                    # two plans (120 candidates each), none clean: this grid does not give clean
                    # plans, so stop looking (the extra re-plans are only
                    # for clean plans that carry too much corridor)
                    clean_plans_unreachable = True
                    logger.warning("no clean plan in two searches on a %dx%d grid for %s: accepting a valid plan instead",
                                   A, B, room_counts)
                    break
                attempt_seed = _random.randint(0, 10_000_000)
            else:
                if not clean_plans_unreachable and (choice is None or choice[0][0]):
                    clean_plans_unreachable = True
                    logger.warning("no clean plan found on a %dx%d grid for %s: accepting a valid plan instead",
                                   A, B, room_counts)
                elif choice is not None and choice[0][1]:
                    # clean plans exist but none under the corridor cap:
                    # later attempts search less before taking the best
                    share_search_failed = True
            if strict and (choice is None or choice[0][0] or choice[0][1]):
                why = "no clean plan" if choice is None or choice[0][0] else "corridor or share rules broken"
                raise PlanNotEligible(f"no acceptable plan on a {A}x{B} grid for {room_counts} ({why})")
            if choice is not None and not clean_plans_unreachable:
                plan = choice[1]
            elif clean_plans_unreachable and choice is not None and attempt == 0:
                plan = choice[1]  # first attempt: reuse the best plan from the search just done
            else:
                # Fail-soft mode (no clean plan on this grid): skip the extended search.
                plan = plan_subgrid_assignment_best(A, B, room_counts, seed=attempt_seed, forced_positions=forced_positions,
                                                compat=tileset.is_room_compatible,
                                                room_sizes=room_sizes, corridor_target=corridor_target,
                                                second_entrance_near_kitchen=second_entrance_near_kitchen,
                                                preferred_positions=preferred_positions,
                                                n_candidates=40, max_search_factor=1)
            # No macro-connectivity gate here: the spine is reserved as
            # one connected piece by construction, and rejecting/retrying
            # on the (cheap but imprecise) macro check wasted attempts
            # that could otherwise reach generation. Corridor unity is
            # verified downstream, after the full fix pipeline runs
            # (entrance-border relocation, room connection rules) --
            # checking it here, before those steps, predicted a
            # pessimistic state that rarely matched the real outcome and
            # just burned the entire attempt budget on every call.
            #
            # Each individual attempt is capped at a fixed ceiling
            # (never the shrinking remaining-budget amount) -- capping
            # by remaining time instead let the budget reach zero before
            # any attempt had a real chance to succeed, causing hard
            # failures instead of just taking longer. A fixed per-attempt
            # cap still bounds how long any single attempt can run, while
            # the outer loop's overall time check (below) is what
            # actually decides when to stop retrying with fresh seeds.
            per_attempt_cap = min(quality_search_time_budget, PER_ATTEMPT_TIME_CAP)
            result = solve_nwfc(
                tileset, A=A, B=B, C=C, enforce_layer2=enforce_layer2,
                context_scorer=context_scorer, max_exterior_backtracks=max_exterior_backtracks,
                room_plan=plan, max_time_seconds=per_attempt_cap,
            )
        except (RuntimeError, ValueError) as exc:
            if verbose:
                print(f"  Attempt {attempt + 1}: generation failed ({exc})")
            if _time.time() - search_start > quality_search_time_budget:
                break
            continue

        counts = count_actual_room_instances(result.global_grid, tileset)
        matched = all(counts.get(rt, 0) == n for rt, n in room_counts.items())
        last_grid, last_plan = result.global_grid, plan
        if verbose:
            print(f"  Attempt {attempt + 1}: counts={counts}, matched={matched}")
        if not matched:
            if _time.time() - search_start > quality_search_time_budget:
                break
            continue

        # Some requested features have a "quality" aspect beyond just
        # matching counts, checkable cheaply on the macro plan alone (a
        # dict lookup, not another generation pass -- unlike the
        # corridor-unity check tried earlier, which required a full
        # post-generation repair pass per attempt and made every call
        # ~50x slower for little benefit). Without this, e.g. a
        # requested balcony or second entrance succeeds only when the
        # macro plan happens to place it well, and the loop had no
        # reason to prefer attempts where that worked over ones where
        # it didn't.
        # A rectangular living room on the edge and one connected
        # corridor are always required of the plan.
        quality_checks = [] if clean_plans_unreachable else [_plan_is_clean(plan, A, B)]
        if second_entrance_near_kitchen:
            # a second entrance is required only where one can be placed: a border
            # corridor cell next to the kitchen
            kit_cells_ = {p for p, rt in plan.items() if rt == "KIT"}
            can_place = any(rt == "CORRIDOR" and (a in (0, A - 1) or b in (0, B - 1))
                            and any((a + da, b + db) in kit_cells_ for da, db in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                            for (a, b), rt in plan.items())
            quality_checks.append(sum(1 for rt in plan.values() if rt == "CORRIDOR_ENTRANCE") >= 2 or not can_place)
        if room_counts.get("BALC", 0) > 0:
            # Each balcony must touch the building's exterior wall (it
            # may be more than one subgrid deep).
            balc_positions = {pos for pos, rt in plan.items() if rt == "BALC"}
            quality_checks.append(all(
                any(a == 0 or a == A - 1 or b == 0 or b == B - 1 for (a, b) in comp)
                for comp in _macro_components(balc_positions)
            ))

        if not quality_checks or all(quality_checks):
            return result.global_grid, plan, attempt + 1, True

        # Track the BEST-scoring match seen so far (most quality checks
        # satisfied), not just the first one -- so if the time budget
        # runs out, we return the closest thing to a full match rather
        # than whichever partial match happened to come first.
        score = sum(quality_checks)
        if score > best_matched_score:
            best_matched_grid, best_matched_plan, best_matched_attempt = result.global_grid, plan, attempt + 1
            best_matched_score = score

        # Time-based budget, not a fixed attempt count: a scenario where
        # each attempt is expensive (e.g. an enlarged balcony on a
        # tightly packed grid) naturally gets few tries before this
        # triggers, while a scenario where attempts are cheap (e.g. a
        # second entrance on an otherwise easy layout) gets to try far
        # more times within the same budget -- a fixed count of "5"
        # tried here previously starved the second-entrance search
        # specifically, since it sometimes legitimately needs more than
        # 5 tries to find a macro placement with both entrance slots,
        # even though each of those tries is nearly instant.
        if _time.time() - search_start > quality_search_time_budget:
            break

    if best_matched_grid is not None:
        return best_matched_grid, best_matched_plan, best_matched_attempt, True

    if last_grid is None:
        # The time budget expired without a single attempt ever
        # completing successfully (every one was interrupted by the
        # per-attempt time cap, or hit backtrack exhaustion) -- rather
        # than returning nothing (which surfaces as a hard failure to
        # the user, worse than a slow-but-successful generation), give
        # one final attempt a genuinely generous time allowance,
        # uncapped by the tight per-attempt limit that caused every
        # prior try to be cut short. This is a last resort, tried once,
        # not a way to silently ignore the time budget in general.
        for _ in range(3):
            attempt_seed = _random.randint(0, 10_000_000)
            try:
                plan = plan_subgrid_assignment_best(
                    A, B, room_counts, seed=attempt_seed, forced_positions=forced_positions,
                    compat=tileset.is_room_compatible,
                    room_sizes=room_sizes, corridor_target=corridor_target,
                    second_entrance_near_kitchen=second_entrance_near_kitchen,
                    preferred_positions=preferred_positions,
                )
                result = solve_nwfc(
                    tileset, A=A, B=B, C=C, enforce_layer2=enforce_layer2,
                    context_scorer=context_scorer, max_exterior_backtracks=max_exterior_backtracks,
                    room_plan=plan, max_time_seconds=20.0,
                )
            except (RuntimeError, ValueError):
                continue
            counts = count_actual_room_instances(result.global_grid, tileset)
            matched = all(counts.get(rt, 0) == n for rt, n in room_counts.items())
            return result.global_grid, plan, max_attempts, matched

    return last_grid, last_plan, max_attempts, False


_GRID_CHOICE_CACHE = {}
_GRID_QUALITY_CACHE = {}


# Master switch for the layout-rule layer: grid growth for the rules and the
# generator's acceptance checks (clean plan, corridor cap). Left on in normal
# use; experiments turn it off to measure what the layer costs and buys.
ENFORCE_LAYOUT_RULES = True

# Wall-clock cap (seconds) on one tile-solve attempt, and on the one-off grid search.
PER_ATTEMPT_TIME_CAP = 4.0
GRID_SEARCH_TIME_BUDGET = 120.0  # a hard stop for a live request (the best grid so far, else a fallback, is used); the search is deterministic unless this is hit. Prebuilding passes a larger one.

# Bump when the layout rules or planner change enough that earlier grid
# choices may be wrong: the on-disk grid cache is keyed on it.
GRID_CACHE_VERSION = "2026-10-21a"
_GRID_CACHE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "grid_cache.json")


def _grid_quality_floors(A, B, floor_counts, compat, tries=4, memo=None):
    """Per floor: (clean plans out of `tries`, typical (median) and best
    estimated tile-corridor share among them) on an A x B grid. Mirrors a
    real build: the ground floor is planned first and its staircase position
    is forced onto the floors above (plan i of an upper floor uses the stair
    of ground-floor plan i), because that constraint is what makes upper
    floors harder. `memo` keeps finished plans, so a second call with more
    tries only plans the new seeds."""
    memo = {} if memo is None else memo
    stairs = {}
    out = []
    for floor_index, counts in enumerate(floor_counts):
        room_sizes, corridor_target = compute_room_sizes_and_grid(counts)[2:]
        room_sizes, corridor_target = _recheck_corridor_for_actual_grid(counts, room_sizes, A, B)
        shares = []
        for seed in range(tries):
            if (floor_index, seed) not in memo:
                kwargs = {}
                if floor_index > 0 and seed in stairs:
                    kwargs["forced_positions"] = {"STAIR": [stairs[seed]]}
                memo[floor_index, seed] = (False, None, None)
                try:
                    plan = plan_subgrid_assignment_best(
                        A, B, dict(counts), seed=seed, compat=compat, n_candidates=40, plain_only=True,
                        room_sizes=room_sizes, corridor_target=corridor_target, **kwargs)
                except ValueError:
                    continue
                living_cells = sum(1 for t in plan.values() if t == "LIV")
                tile_shares = estimated_tile_shares(plan, A, B)
                if (_plan_is_clean(plan, A, B) and _plan_counts_match(plan, counts) and _share_problems(plan, A, B, tile_shares) == 0
                        and (counts.get("LIV", 0) == 0 or living_cells >= max(4, int(0.10 * A * B)))):
                    stair_cells = sorted(p for p, t in plan.items() if t == "STAIR")
                    memo[floor_index, seed] = (True, tile_shares.get("CORRIDOR", 0.0) + tile_shares.get("CORRIDOR_ENTRANCE", 0.0),
                                               stair_cells[0] if stair_cells else None)
            ok, share, stair = memo[floor_index, seed]
            if ok:
                shares.append(share)
                if floor_index == 0 and stair:
                    stairs[seed] = stair
        typical = sorted(shares)[len(shares) // 2] if shares else None
        out.append((len(shares), typical, min(shares) if shares else None))
    return out


class _CompatTable:
    """Picklable stand-in for Tileset.is_room_compatible (so grid
    candidates can be evaluated in worker processes)."""

    def __init__(self, table, threshold=0.5):
        self.table = table
        self.threshold = threshold

    def __call__(self, room_a, room_b):
        return float(self.table.get(room_a, {}).get(room_b, False)) >= self.threshold


def _grid_cache_key(floor_counts):
    # the settings that decide which grid wins are part of the key, so
    # changing the corridor cap or trim target cannot reuse a stale choice
    settings = f"{CORRIDOR_ACCEPT_SHARE:.3f}/{CORRIDOR_TRIM_TARGET:.3f}/{TRIM_SHORTLIST}/{FORBID_LIV_BALC_CONTACT}"
    return GRID_CACHE_VERSION + "|" + settings + "|" + json.dumps(
        sorted(sorted(c.items()) for c in floor_counts), separators=(",", ":"))


# Grid choices for the common requests, shipped with the code (built by
# experiments/prebuild_grids.py), so their first request needs no search. The
# local cache file overrides it; NWFC_NO_PREBUILT=1 ignores it.
_PREBUILT_GRID_FILE = os.path.join(os.path.dirname(_GRID_CACHE_FILE), "grid_cache_prebuilt.json")


def _load_grid_cache():
    merged = {}
    for path in (() if os.environ.get("NWFC_NO_PREBUILT") else (_PREBUILT_GRID_FILE,)) + (_GRID_CACHE_FILE,):
        try:
            with open(path) as fh:
                merged.update(json.load(fh))
        except (OSError, ValueError):
            pass
    return merged


def _store_grid_choice(key, grid):
    try:
        cache = _load_grid_cache()
        cache[key] = list(grid)
        os.makedirs(os.path.dirname(_GRID_CACHE_FILE), exist_ok=True)
        tmp = _GRID_CACHE_FILE + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(cache, fh, indent=0, sort_keys=True)
        os.replace(tmp, _GRID_CACHE_FILE)
    except OSError:
        pass  # the cache is only an optimisation


def _evaluate_grid_candidate(args):
    """Worker: (a, b, floor_counts, compat) -> (a, b, ok, worst typical
    corridor share, worst best-case share). ok means every floor got clean
    plans reliably."""
    a, b, floor_counts, compat = args
    memo = {}
    if any(r[0] < 1 for r in _grid_quality_floors(a, b, floor_counts, compat, tries=2, memo=memo)):
        return a, b, False, None, None
    results = _grid_quality_floors(a, b, floor_counts, compat, tries=4, memo=memo)
    if any(r[0] < 3 or r[1] is None for r in results):
        return a, b, False, None, None
    return a, b, True, max(r[1] for r in results), max(r[2] for r in results)


def _search_in_child_process(floor_counts, table, n_workers, time_budget):
    """choose_shared_grid in a fresh process (grid_search_cli.py); None if that fails."""
    import subprocess
    import sys
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grid_search_cli.py")
    job = json.dumps({"floor_counts": floor_counts, "table": table, "cache_file": _GRID_CACHE_FILE,
                      "time_budget": time_budget})
    try:
        done = subprocess.run([sys.executable, script], input=job, capture_output=True, text=True,
                              timeout=time_budget + 120, env={**os.environ, "NWFC_WORKERS": str(n_workers)})
        return tuple(json.loads(done.stdout.strip().splitlines()[-1])) if done.returncode == 0 else None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def choose_shared_grid(floor_counts: Sequence[Dict[str, int]], compat=None, max_growth: int = 5,
                       time_budget: Optional[float] = None, workers: Optional[int] = None) -> Tuple[int, int]:
    """Pick ONE grid for all floors of a building: the smallest-area grid
    near the base size on which EVERY floor reliably gets plans that meet
    the layout rules, with every floor's corridor within
    CORRIDOR_TRIM_TARGET of its tile grid; if none meets the cap, the
    feasible grid with the lowest worst-floor corridor share. A grid
    picked per floor and then maxed leaves the smaller floors with lots of
    spare corridor, so the floors have to be chosen for together.

    Candidates are evaluated in parallel (worker processes) in batches,
    smallest area first, and the choice is cached in memory and on disk
    (data/grid_cache.json) per room mix.
    """
    import time as _time
    import dense_placement
    time_budget = GRID_SEARCH_TIME_BUDGET if time_budget is None else time_budget
    search_started = _time.time()
    floor_counts = [dict(c) for c in floor_counts]
    if not ENFORCE_LAYOUT_RULES:
        bases = [compute_room_sizes_and_grid(c) for c in floor_counts]
        return max(b[0] for b in bases), max(b[1] for b in bases)
    key = _grid_cache_key(floor_counts)
    if key in _GRID_CHOICE_CACHE:
        return _GRID_CHOICE_CACHE[key]
    on_disk = _load_grid_cache().get(key)
    if on_disk:
        _GRID_CHOICE_CACHE[key] = tuple(on_disk)
        return _GRID_CHOICE_CACHE[key]

    bases = [compute_room_sizes_and_grid(c) for c in floor_counts]
    A0, B0 = max(b[0] for b in bases), max(b[1] for b in bases)

    def plausible(a, b):
        for counts, base in zip(floor_counts, bases):
            sizes = base[2]
            bed_n, bath_n = counts.get("BED", 0), counts.get("BATH", 0)
            if bed_n > 0 and bath_n > 0:
                beds, baths, _, _ = dense_placement.reserve_suites(
                    bed_n, bath_n, sizes.get("BED", 2), sizes.get("BATH", 1), min_buffer=1,
                    max_width=b, max_height=a)
                cells = [c for fp in beds + baths for c in fp]
                if not all(0 <= r < a and 0 <= c < b for r, c in cells):
                    return False
                loose = bath_n - len(baths)
                need_other = (sizes.get("KIT", 0) * counts.get("KIT", 0)
                              + min(sizes.get("LIV", 0), int(0.2 * a * b)) * counts.get("LIV", 0)
                              + loose * sizes.get("BATH", 1) + counts.get("STAIR", 0))
                if a * b - len(cells) < need_other + math.ceil(0.15 * a * b):
                    return False
        return True

    # a grid needs room to arrange the main rooms in more than one way
    min_cells = GRID_CELLS_PER_MAIN_ROOM * max(c.get("BED", 0) + 2 for c in floor_counts)
    def window(growth):
        return sorted(
            {(a, b) for a in range(max(3, A0 - 1), A0 + growth + 1) for b in range(max(3, B0 - 1), B0 + growth + 1)
             if max(a, b) <= 1.5 * min(a, b) and a * b >= min_cells and plausible(a, b)},
            key=lambda ab: (ab[0] * ab[1], abs(ab[0] - ab[1])))

    tested = set()

    table = getattr(getattr(compat, "__self__", None), "adjacency_compatibility", None)
    compat_obj = _CompatTable(table) if table is not None else compat
    n_workers = workers if workers is not None else int(os.environ.get("NWFC_WORKERS", max(1, min(8, os.cpu_count() or 1))))

    import threading as _threading
    if n_workers > 1 and _threading.active_count() > 1 and table is not None:
        # a threaded host cannot fork workers: search in a fresh child process instead
        found = _search_in_child_process(floor_counts, table, n_workers, time_budget)
        if found:
            _GRID_CHOICE_CACHE[key] = found
            return found

    feasible = []  # (worst best-case corridor share, area, grid, worst typical share) for grids with reliably clean plans
    within_cap = []  # those whose best case is under the corridor cap: once there is one, much larger grids are not tried
    started = _time.time()
    # Typical (median) plans must sit a little under the acceptance cap so
    # most of a seed's plans pass it.
    accept = CORRIDOR_ACCEPT_SHARE - 0.02
    pool = None
    if n_workers > 1:
        # Plain "fork" workers: they do not re-import (and so re-run) the
        # calling script the way "spawn"/"forkserver" do, which matters
        # for scripts without a main guard. Forking is only safe from a
        # single-threaded process, so in a threaded host (e.g. Streamlit)
        # the search simply runs sequentially.
        try:
            import concurrent.futures as _cf
            import multiprocessing as _mp
            import threading as _threading
            if "fork" in _mp.get_all_start_methods() and _threading.active_count() == 1:
                pool = _cf.ProcessPoolExecutor(max_workers=n_workers, mp_context=_mp.get_context("fork"))
        except Exception:
            pool = None
    try:
        # a dense floor may need a grid well beyond the usual window: widen it only when nothing in it gets under the corridor cap
        for growth in (max_growth, max_growth + 6):
            candidates = [c for c in window(growth) if c not in tested][:32]
            for start in range(0, len(candidates), n_workers):
                # Deterministic bound: once some grid is feasible, grids more than 35% larger
                # in area are not worth looking at.
                if within_cap and candidates[start][0] * candidates[start][1] > 1.35 * min(f[1] for f in within_cap):
                    break
                if _time.time() - started > time_budget:
                    break  # hard stop: normally every candidate is evaluated, so the result does not depend on speed
                batch = candidates[start:start + n_workers]
                tested.update(batch)
                jobs = [(a, b, floor_counts, compat_obj) for a, b in batch]
                if pool is not None:
                    try:
                        results = list(pool.map(_evaluate_grid_candidate, jobs))
                    except Exception:
                        pool.shutdown(wait=True, cancel_futures=True)
                        pool = None
                        results = [_evaluate_grid_candidate(j) for j in jobs]
                else:
                    results = [_evaluate_grid_candidate(j) for j in jobs]
                for a, b, ok, worst, worst_best in results:  # ascending area
                    if not ok:
                        continue
                    if worst <= accept:
                        _GRID_CHOICE_CACHE[key] = (a, b)
                        _store_grid_choice(key, (a, b))
                        logger.info("grid %dx%d chosen for %s: typical worst-floor corridor %.1f%% (%.1fs, %d candidates)",
                                    a, b, floor_counts, 100 * worst, _time.time() - search_started, len(candidates))
                        return a, b
                    feasible.append((worst_best, a * b, (a, b), worst))
                    if worst_best <= CORRIDOR_ACCEPT_SHARE:
                        within_cap.append(feasible[-1])
            if within_cap or _time.time() - started > time_budget:
                break
    finally:
        if pool is not None:
            # wait=True joins the pool's manager thread; left running it would make the next
            # search in this process see an extra thread and fall back to running sequentially
            pool.shutdown(wait=True, cancel_futures=True)
    if feasible:
        # None met the target. The generator re-plans many times and keeps the
        # best plan, so what a grid can reach is its BEST-case corridor share:
        # take the smallest grid within a point of the best best-case found
        # (a much bigger grid is not worth a fraction of a point).
        floor_share = min(f[0] for f in feasible)
        _, _, result, worst = min((f for f in feasible if f[0] <= floor_share + 0.01), key=lambda f: f[1])
    else:
        result = (A0 + 3, B0 + 3)
    _GRID_CHOICE_CACHE[key] = result
    _store_grid_choice(key, result)
    if feasible:
        logger.warning("no grid met the corridor target for %s; using %dx%d (typical worst floor %.1f%%)",
                       floor_counts, result[0], result[1], 100 * worst)
    else:
        logger.warning("no grid gave clean plans for %s; falling back to %dx%d", floor_counts, *result)
    return result


def grow_grid_for_layout_rules(A: int, B: int, counts: Dict[str, int], sizes: Dict[str, int], compat=None,
                               max_growth: int = 5) -> Tuple[int, int]:
    """Single-floor version of choose_shared_grid (kept for callers that
    size one floor at a time, e.g. the app)."""
    return choose_shared_grid([counts], compat=compat, max_growth=max_growth)
