"""Standalone reserved-slot placement for high-density same-type room
requests (many bedrooms and/or bathrooms).

This module has NO dependencies on the rest of the codebase and is not
called by anything yet -- it is built and verified entirely in
isolation first.

Version 2: rewritten for space efficiency after the v1 layout was
verified (via direct rendering) to be far too sparse for practical use
-- v1 padded a buffer margin onto EVERY slot's own dimensions (wasting
one extra buffer's worth of space at the edge of every row/column) and
stacked bedrooms and bathrooms as two independently-sized regions with
a mismatched shared width, leaving large unused margins. Both issues
are fixed here:
  - Buffers are now placed ONLY between adjacent slots (n slots need
    n-1 buffer gaps, not n), which was the larger source of waste.
  - Bedrooms and bathrooms are packed into ONE shared bounding width
    computed from both types together, rather than each computing its
    own width independently and taking the max (which wasted space
    whenever the two widths didn't match).
"""
import functools
import math

# Bedroom proportions: long side to short side, measured on the finished tiles.
# A room of h x w planner cells is (3h+1) x (3w+1) tiles, but a bathroom beside
# it takes the shared tile line (it outranks the bedroom there), so a bedroom
# with a bathroom on one side is one tile column narrower, on both sides two.
# "kind" = number of bathrooms beside a bedroom: 0 (none), 1 (suite), 2 (double).
BEDROOM_RATIO_MIN, BEDROOM_RATIO_MAX = 1.25, 1.5


def bedroom_ratio_ok(rows, cols):
    """True if a bedroom of this many tile rows and columns has a long:short ratio within the limits."""
    lo, hi = sorted((rows, cols))
    return lo > 0 and BEDROOM_RATIO_MIN - 1e-9 <= hi / lo <= BEDROOM_RATIO_MAX + 1e-9


@functools.lru_cache(maxsize=None)
def _ratio_shapes(kind):
    """Every (h, w) in planner cells whose tile proportions are within the limits."""
    return tuple((h, w) for h in range(1, 13) for w in range(1, 13) if bedroom_ratio_ok(3 * h + 1, 3 * w + 1 - kind))


def kinds_for(bed_count, bath_count):
    """The bedroom kinds a floor with these counts has (see BEDROOM_RATIO_MIN)."""
    n_with_bath = min(bed_count, bath_count)
    n_double = min(max(0, bath_count - bed_count), bed_count)
    return tuple(k for k, n in ((2, n_double), (1, n_with_bath - n_double), (0, bed_count - n_with_bath)) if n > 0)


SHAPE_AREA_SLACK = 1.6   # with an rng, shapes up to this multiple of the nearest shape's area are candidates


def bed_dims(size, kinds=(1,), rng=None):
    """{kind: (width, height)} in planner cells: for each kind the proportion-valid shape whose
    area is closest to `size` (the larger one on a tie). Kinds 1 and 2 share one height, so
    every bathroom, as tall as its bedroom, is the same size.

    With an rng the shape is drawn at random from the valid shapes whose area is at least that of
    the nearest one (so a bedroom is never smaller than planned) and at most SHAPE_AREA_SLACK
    times it, so that a floor can find a bedroom shape that fits its grid without wasted space."""
    kinds, out = set(kinds), {}
    nearest = lambda shapes: min(shapes, key=lambda hw: (abs(hw[0] * hw[1] - size), -hw[0] * hw[1], hw))
    with_bath = kinds & {1, 2}
    heights = {}                       # h -> {kind: [(h, w), ...]} for the heights every bath-side kind has a shape at
    if with_bath:
        for h in range(1, 13):
            options = {k: [hw for hw in _ratio_shapes(k) if hw[0] == h] for k in with_bath}
            if all(options.values()):
                heights[h] = options
        best_h = min(heights, key=lambda h: (sum(abs(hw[0] * hw[1] - size) for hw in (nearest(v) for v in heights[h].values())), h))
        base = {k: nearest(v) for k, v in heights[best_h].items()}
        planned = {k: hw[0] * hw[1] for k, hw in base.items()}
    if 0 in kinds:
        base0 = nearest(_ratio_shapes(0))
    if rng is None:
        if with_bath:
            out.update({k: (w, h) for k, (h, w) in base.items()})
        if 0 in kinds:
            out[0] = (base0[1], base0[0])
        return out
    in_window = lambda hw, area: area <= hw[0] * hw[1] <= SHAPE_AREA_SLACK * area
    if with_bath:
        usable = [h for h, options in heights.items()
                  if all(any(in_window(hw, planned[k]) for hw in v) for k, v in options.items())]
        h = rng.choice(usable)
        out.update({k: (w, hh) for k, v in heights[h].items()
                    for hh, w in [rng.choice([hw for hw in v if in_window(hw, planned[k])])]})
    if 0 in kinds:
        h, w = rng.choice([hw for hw in _ratio_shapes(0) if in_window(hw, base0[0] * base0[1])])
        out[0] = (w, h)
    return out


def bed_shapes_at_least(size, kind, rng=None):
    """Every proportion-valid bedroom shape (width, height) of at least `size` planner cells, best
    first: with an rng one drawn from those up to SHAPE_AREA_SLACK times the smallest area leads,
    and the rest follow by area, so a placer can fall back to the next shape when one does not fit."""
    shapes = sorted((hw for hw in _ratio_shapes(kind) if hw[0] * hw[1] >= size), key=lambda hw: (hw[0] * hw[1], hw))
    if not shapes:
        shapes = [max(_ratio_shapes(kind), key=lambda hw: hw[0] * hw[1])]
    if rng is not None:
        area = shapes[0][0] * shapes[0][1]
        first = rng.choice([hw for hw in shapes if hw[0] * hw[1] <= SHAPE_AREA_SLACK * area])
        shapes = [first] + [hw for hw in shapes if hw != first]
    return [(w, h) for h, w in shapes]


def _room_dims_for_size(size, min_aspect_ratio=0.30):
    """Best (width, height) for a room of `size` subgrids satisfying the
    minimum aspect ratio, preferring the closest-to-square factor pair
    and the smallest area that achieves it."""
    best = None
    for w in range(1, size + 1):
        for h in range(1, size + 1):
            if w * h < size:
                continue
            ratio = min(w, h) / max(w, h)
            if ratio < min_aspect_ratio:
                continue
            area = w * h
            if best is None or area < best[0] or (area == best[0] and abs(w - h) < abs(best[1] - best[2])):
                best = (area, w, h)
    if best is None:
        return size, 1
    return best[1], best[2]


def _best_layout(n, room_w, room_h, min_buffer, min_block_ratio=0.35):
    """Search all (rows, cols) with rows*cols >= n and rows*cols <= n +
    max(1, n//3) (a small padding allowance, not a jump to the next
    "nicer" composite count) for the one minimizing actual bounding-box
    area given this room's specific (possibly non-square) shape and the
    buffer cost -- among layouts whose OVERALL block also has a
    reasonable aspect ratio (>= min_block_ratio). Minimizing raw area
    alone can pick an extremely elongated block (verified directly: a
    29x2 arrangement for 3 rooms, which minimized total area but would
    look like a corridor, not a house, regardless of how little space
    it wasted). Falls back to the minimal-area option if no candidate
    meets the ratio (rare, only for very large n where every option is
    already elongated one way)."""
    candidates = []
    max_slots = n + max(1, n // 3)
    for rows in range(1, n + 1):
        cols = math.ceil(n / rows)
        if rows * cols > max_slots:
            continue
        width = cols * room_w + (cols - 1) * min_buffer
        height = rows * room_h + (rows - 1) * min_buffer
        area = width * height
        block_ratio = min(width, height) / max(width, height) if max(width, height) > 0 else 1.0
        candidates.append((area, block_ratio, rows, cols))

    reasonable = [c for c in candidates if c[1] >= min_block_ratio]
    pool = reasonable if reasonable else candidates
    best = min(pool, key=lambda c: c[0])
    return best[2], best[3]


def _packed_block_size(room_w, room_h, count, min_buffer):
    """Total (width, height) needed to pack `count` slots of room_w x
    room_h into the most compact valid grid for this room's shape, with
    min_buffer cells ONLY between adjacent slots (not around every
    slot's outer edge)."""
    rows, cols = _best_layout(count, room_w, room_h, min_buffer)
    width = cols * room_w + (cols - 1) * min_buffer
    height = rows * room_h + (rows - 1) * min_buffer
    return width, height, rows, cols


def reserve_bed_bath_layout(bed_count, bath_count, bed_size, bath_size,
                             min_buffer=2, min_aspect_ratio=0.30, top_left=(0, 0)):
    """Compute separated footprints for `bed_count` bedrooms and
    `bath_count` bathrooms together, sharing one bounding width and
    stacked with a single buffer gap between the two groups (not two
    independently-sized regions as in v1).

    Returns (bed_footprints, bath_footprints, total_height, total_width)
    -- both footprint lists are guaranteed full count, correct size,
    minimum aspect ratio, and mutual separation (within each type and
    across types) by construction.
    """
    bed_w, bed_h = _room_dims_for_size(bed_size, min_aspect_ratio) if bed_count > 0 else (0, 0)
    bath_w, bath_h = _room_dims_for_size(bath_size, min_aspect_ratio) if bath_count > 0 else (0, 0)

    bed_block_w, bed_block_h, _, _ = (
        _packed_block_size(bed_w, bed_h, bed_count, min_buffer) if bed_count > 0 else (0, 0, 0, 0)
    )
    bath_block_w, bath_block_h, _, _ = (
        _packed_block_size(bath_w, bath_h, bath_count, min_buffer) if bath_count > 0 else (0, 0, 0, 0)
    )

    shared_width = max(bed_block_w, bath_block_w)
    ox, oy = top_left

    bed_footprints = []
    if bed_count > 0:
        bed_rows_eff, bed_cols_eff = _best_layout(bed_count, bed_w, bed_h, min_buffer)
        idx = 0
        for gr in range(bed_rows_eff):
            for gc in range(bed_cols_eff):
                if idx >= bed_count:
                    break
                top = ox + gr * (bed_h + min_buffer)
                left = oy + gc * (bed_w + min_buffer)
                bed_footprints.append([(top + i, left + j) for i in range(bed_h) for j in range(bed_w)])
                idx += 1
            if idx >= bed_count:
                break
        bed_block_h = bed_rows_eff * bed_h + (bed_rows_eff - 1) * min_buffer

    bath_footprints = []
    if bath_count > 0:
        bath_top = ox + (bed_block_h + min_buffer if bed_count > 0 else 0)
        bath_rows_eff, bath_cols_eff = _best_layout(bath_count, bath_w, bath_h, min_buffer)
        idx = 0
        for gr in range(bath_rows_eff):
            for gc in range(bath_cols_eff):
                if idx >= bath_count:
                    break
                top = bath_top + gr * (bath_h + min_buffer)
                left = oy + gc * (bath_w + min_buffer)
                bath_footprints.append([(top + i, left + j) for i in range(bath_h) for j in range(bath_w)])
                idx += 1
            if idx >= bath_count:
                break
        bath_block_h = bath_rows_eff * bath_h + (bath_rows_eff - 1) * min_buffer

    total_height = (bed_block_h if bed_count > 0 else 0) \
        + (min_buffer if bed_count > 0 and bath_count > 0 else 0) \
        + (bath_block_h if bath_count > 0 else 0)
    total_width = shared_width

    return bed_footprints, bath_footprints, total_height, total_width


def reserve_bed_bath_layout_paired(bed_count, bath_count, bed_size, bath_size,
                                    min_buffer=1, min_aspect_ratio=0.30, top_left=(0, 0), avoid=None):
    """Like reserve_bed_bath_layout_packed, but preserves the
    bathroom-adjacent-to-bedroom architectural rule: for
    min(bed_count, bath_count) pairs, bundles one bedroom with one
    bathroom into a single combined "suite" rectangle (bathroom flush
    against the bedroom's side, height matched to the bedroom's own
    height, exactly as the earlier ensuite-matching logic did) before
    packing. Only bedrooms/bathrooms left over after pairing (when the
    two counts differ) are packed as independent, unpaired rectangles.

    Plain shelf-packing (reserve_bed_bath_layout_packed) treats every
    room as an independent rectangle to pack wherever it fits most
    efficiently, which is what makes it space-efficient -- but it also
    means a bathroom can end up nowhere near any bedroom at all.
    Verified directly: 0 of 6 generated floors had any bathroom
    actually adjacent to a bedroom under that approach. Packing
    pre-bundled suites instead guarantees the adjacency by
    construction, at the cost of some packing flexibility (a suite is
    a single, less flexible shape to place than its two rooms packed
    independently).

    avoid: optional set of (row, col) cells this layout must not use --
    e.g. a staircase pinned to a fixed macro position on an upper floor
    to align with the floor below. When a candidate placement would
    overlap one of these, the shelf position is advanced past it (or a
    new shelf is started if the whole row ahead is blocked) rather than
    colliding. Verified directly this was needed: a forced position
    anywhere other than row 0 of the grid collided with this layout's
    placement before this was added.

    Returns (bed_footprints, bath_footprints, total_height, total_width).
    """
    avoid = avoid or set()
    bed_w, bed_h = _room_dims_for_size(bed_size, min_aspect_ratio) if bed_count > 0 else (0, 0)
    bath_w, bath_h = _room_dims_for_size(bath_size, min_aspect_ratio) if bath_count > 0 else (0, 0)

    n_pairs = min(bed_count, bath_count)
    n_extra_bed = bed_count - n_pairs
    n_extra_bath = bath_count - n_pairs

    # Each suite: bathroom's height matched to the bedroom's height
    # (the same ensuite-matching principle as the earlier sequential
    # placement), bathroom flush against the bedroom's right side with
    # NO gap between them -- they are intentionally adjacent, not
    # separated same-type instances.
    suite_bath_w = max(1, math.ceil(bath_size / bed_h)) if n_pairs > 0 else 0
    suite_w = bed_w + suite_bath_w
    suite_h = bed_h

    # Units to pack: each pair is one combined rectangle; each leftover
    # bedroom or bathroom is its own independent rectangle. A buffer
    # applies BETWEEN different units (so suite-to-suite and
    # suite-to-leftover stay separated), never inside a suite.
    units = []
    for _ in range(n_pairs):
        units.append(("SUITE", suite_w, suite_h))
    for _ in range(n_extra_bed):
        units.append(("BED", bed_w, bed_h))
    for _ in range(n_extra_bath):
        units.append(("BATH", bath_w, bath_h))

    if not units:
        return [], [], 0, 0

    total_area = sum(w * h for _, w, h in units)
    target_width = max(w for _, w, h in units) + math.ceil(math.sqrt(total_area))

    units.sort(key=lambda u: -u[2])  # tallest first

    ox, oy = top_left
    shelf_y = ox
    shelf_x = oy
    shelf_height = 0
    bed_footprints, bath_footprints = [], []
    max_x_used = oy

    def collides(y, x, w, h):
        if not avoid:
            return False
        return any((y + i, x + j) in avoid for i in range(h) for j in range(w))

    for kind, w, h in units:
        if shelf_x != oy and shelf_x + w > oy + target_width:
            shelf_y += shelf_height + min_buffer
            shelf_x = oy
            shelf_height = 0

        # Advance past any obstacle in this row; if advancing runs off
        # the target width, start a fresh shelf below instead.
        guard = 0
        while collides(shelf_y, shelf_x, w, h) and guard < 200:
            shelf_x += 1
            if shelf_x + w > oy + target_width:
                shelf_y += max(shelf_height, h) + min_buffer
                shelf_x = oy
                shelf_height = 0
            guard += 1

        if kind == "SUITE":
            bed_cells = [(shelf_y + i, shelf_x + j) for i in range(bed_h) for j in range(bed_w)]
            bath_cells = [(shelf_y + i, shelf_x + bed_w + j) for i in range(suite_h) for j in range(suite_bath_w)]
            bed_footprints.append(bed_cells)
            bath_footprints.append(bath_cells)
        elif kind == "BED":
            bed_footprints.append([(shelf_y + i, shelf_x + j) for i in range(h) for j in range(w)])
        else:
            bath_footprints.append([(shelf_y + i, shelf_x + j) for i in range(h) for j in range(w)])

        shelf_x += w + min_buffer
        shelf_height = max(shelf_height, h)
        max_x_used = max(max_x_used, shelf_x - min_buffer)

    total_height = shelf_y + shelf_height - ox
    total_width = max_x_used - oy

    return bed_footprints, bath_footprints, total_height, total_width


def reserve_bed_bath_layout_packed(bed_count, bath_count, bed_size, bath_size,
                                    min_buffer=2, min_aspect_ratio=0.30, top_left=(0, 0)):
    """Like reserve_bed_bath_layout, but packs bedrooms and bathrooms
    together as one shared pool of rectangles (shelf-packing), instead
    of as two independently-sized stacked blocks. Stacking two blocks
    wastes space whenever one type's natural width doesn't match the
    other's; interleaving lets a row of tall bedrooms sit directly
    beside a row of short bathrooms, sharing the same shelf, which
    verified directly to meaningfully shrink the total bounding area
    for a realistic bed/bath mix.

    Algorithm: classic shelf-packing. All rectangles (both types) are
    sorted tallest-first. Rectangles are placed left-to-right on the
    current shelf (row) until the target width would be exceeded, then
    a new shelf starts below the tallest rectangle placed on the
    previous shelf. The target width is chosen to roughly match a
    reasonable overall aspect ratio for the combined block.

    Returns (bed_footprints, bath_footprints, total_height, total_width).
    """
    bed_w, bed_h = _room_dims_for_size(bed_size, min_aspect_ratio) if bed_count > 0 else (0, 0)
    bath_w, bath_h = _room_dims_for_size(bath_size, min_aspect_ratio) if bath_count > 0 else (0, 0)

    rects = [("BED", bed_w, bed_h) for _ in range(bed_count)] + \
            [("BATH", bath_w, bath_h) for _ in range(bath_count)]
    if not rects:
        return [], [], 0, 0

    total_area = sum(w * h for _, w, h in rects)
    # Target width for a roughly-square overall block, nudged wider
    # since shelf-packing tends to leave more slack in height than
    # width -- verified empirically to land close to a good ratio.
    target_width = max(w for _, w, h in rects) + math.ceil(math.sqrt(total_area))

    rects.sort(key=lambda r: -r[2])  # tallest first

    ox, oy = top_left
    shelf_y = ox
    shelf_x = oy
    shelf_height = 0
    bed_footprints, bath_footprints = [], []
    max_x_used = oy

    for kind, w, h in rects:
        if shelf_x != oy and shelf_x + w > oy + target_width:
            # Start a new shelf below the current one.
            shelf_y += shelf_height + min_buffer
            shelf_x = oy
            shelf_height = 0

        cells = [(shelf_y + i, shelf_x + j) for i in range(h) for j in range(w)]
        if kind == "BED":
            bed_footprints.append(cells)
        else:
            bath_footprints.append(cells)

        shelf_x += w + min_buffer
        shelf_height = max(shelf_height, h)
        max_x_used = max(max_x_used, shelf_x - min_buffer)

    total_height = shelf_y + shelf_height - ox
    total_width = max_x_used - oy

    return bed_footprints, bath_footprints, total_height, total_width


def suite_bath_dims(bed_size, bath_size, kinds=(1,)):
    """(width, height) of every bathroom in a suite layout: exactly as
    tall as the bedroom it sits against, so the bathroom's full length
    lines up with the bedroom's full side."""
    dims = bed_dims(bed_size, kinds)
    _, bed_h = dims[1] if 1 in dims else dims[2]
    return max(1, math.ceil(bath_size / bed_h)), bed_h


def _reserve_suites_upright(bed_count, bath_count, bed_size, bath_size,
                   min_buffer=1, min_aspect_ratio=0.30, top_left=(0, 0), avoid=None,
                   max_width=None, max_height=None, rng=None, vary=True):
    """Pack bedrooms with flush bathrooms ("suites") as rectangles.

    Every bathroom has the same dimensions (suite_bath_dims) and lines
    up with a full side of its bedroom. Bedrooms get a bathroom on their
    right; when there are more bathrooms than bedrooms, bedrooms get a
    second bathroom on their left. Bathrooms beyond that (more than two
    per bedroom) are not placed here: the caller places them.

    max_width / max_height bound the packed block (the grid size). Several
    shelf widths are tried and the most compact packing that fits inside
    the bounds and clear of `avoid` cells is used; if none fits, the
    packing for the widest allowed shelf is returned and the caller's
    bounds check rejects it.

    rng: optional random.Random; shuffles the order of the units so layouts
    differ from seed to seed.

    Returns (bed_footprints, bath_footprints, total_height, total_width),
    like reserve_bed_bath_layout_paired.
    """
    avoid = avoid or set()
    if bed_count <= 0:
        return [], [], 0, 0
    kinds = kinds_for(bed_count, bath_count)
    dims = bed_dims(bed_size, kinds, rng)      # bedroom shapes with valid proportions, per kind (seeded draw)
    bath_w = max(1, math.ceil(bath_size / next((dims[k][1] for k in (1, 2) if k in dims), 1)))   # bathrooms are as tall as their bedroom

    n_with_bath = min(bed_count, bath_count)
    n_double = min(max(0, bath_count - bed_count), bed_count)
    units = []  # (kind, width, height)
    for i in range(bed_count):
        if i < n_double:
            bw, bh = dims[2]
            units.append(("DOUBLE", bath_w + bw + bath_w, bh))
        elif i < n_with_bath:
            bw, bh = dims[1]
            units.append(("SUITE", bw + bath_w, bh))
        else:
            bw, bh = dims[0]
            units.append(("BED", bw, bh))
    if rng is not None:
        rng.shuffle(units)  # which bedroom gets which bathroom layout varies with the seed
    units.sort(key=lambda u: -u[2])  # stable: equal-height units keep the shuffled order

    ox, oy = top_left
    widest_unit = max(w for _, w, h in units)

    def collides(y, x, w, h):
        return any((y + i, x + j) in avoid for i in range(h) for j in range(w))

    def rect(y, x, w, h):
        return [(y + i, x + j) for i in range(h) for j in range(w)]

    def pack(target_width):
        shelf_y, shelf_x, shelf_height = ox, oy, 0
        beds, baths = [], []
        max_x_used = oy
        for kind, w, h in units:
            if shelf_x != oy and shelf_x + w > oy + target_width:
                shelf_y += shelf_height + min_buffer
                shelf_x, shelf_height = oy, 0
            guard = 0
            while collides(shelf_y, shelf_x, w, h) and guard < 200:
                shelf_x += 1
                if shelf_x + w > oy + target_width:
                    shelf_y += max(shelf_height, h) + min_buffer
                    shelf_x, shelf_height = oy, 0
                guard += 1
            if kind == "DOUBLE":
                bed_w = w - 2 * bath_w
                baths.append(rect(shelf_y, shelf_x, bath_w, h))
                beds.append(rect(shelf_y, shelf_x + bath_w, bed_w, h))
                baths.append(rect(shelf_y, shelf_x + bath_w + bed_w, bath_w, h))
            elif kind == "SUITE":
                bed_w = w - bath_w
                beds.append(rect(shelf_y, shelf_x, bed_w, h))
                baths.append(rect(shelf_y, shelf_x + bed_w, bath_w, h))
            else:
                beds.append(rect(shelf_y, shelf_x, w, h))
            shelf_x += w + min_buffer
            shelf_height = max(shelf_height, h)
            max_x_used = max(max_x_used, shelf_x - min_buffer)
        return beds, baths, shelf_y + shelf_height - ox, max_x_used - oy

    if max_width is None:
        total_area = sum(w * h for _, w, h in units)
        return pack(widest_unit + math.ceil(math.sqrt(total_area)))

    fitting = []
    for tw in range(widest_unit, max(widest_unit, max_width - oy) + 1):
        beds, baths, th, tw_used = pack(tw)
        cells = [c for fp in beds + baths for c in fp]
        fits = (max_height is None or ox + th <= max_height) and oy + tw_used <= max_width \
            and not any(c in avoid for c in cells)
        if fits:
            fitting.append((th * tw_used, beds, baths, th, tw_used))
    if fitting:
        fitting.sort(key=lambda f: f[0])
        if rng is None or not vary:
            chosen = fitting[0]
        else:
            # any packing within 35% of the most compact is acceptable: the
            # block shape (and so the corridor layout around it) varies
            near = [f for f in fitting if f[0] <= fitting[0][0] * 1.35]
            chosen = rng.choice(near)
            chosen = _shift_block(chosen, rng, avoid, ox, oy, max_width, max_height)
        return chosen[1], chosen[2], chosen[3], chosen[4]
    return pack(max(widest_unit, max_width - oy))


def _shift_block(packed, rng, avoid, ox, oy, max_width, max_height):
    """Slide a packed suite block to another corner of the spare space.

    The block moves rigidly, so every bathroom stays flush against its
    bedroom and all dimensions are unchanged. Only shifts that stay inside
    the grid and clear of `avoid` are used; with none, the block stays."""
    _, beds, baths, th, tw = packed
    if max_height is None:
        return packed
    options = []
    # corners only: the block stays against the building edge, so the
    # corridor still wraps it instead of leaving odd gaps
    for dy in {0, max_height - (ox + th)}:
        for dx in {0, max_width - (oy + tw)}:
            if dy == 0 and dx == 0:
                continue
            if all((r + dy, c + dx) not in avoid for fp in beds + baths for r, c in fp):
                options.append((dy, dx))
    if not options or rng.random() < 0.25:
        return packed
    dy, dx = rng.choice(options)
    move = lambda fps: [[(r + dy, c + dx) for r, c in fp] for fp in fps]
    return (packed[0], move(beds), move(baths), th + dy, tw + dx)


def _edge_suites(bed_count, bath_count, bed_size, bath_size, min_aspect_ratio, avoid, max_width, max_height, rng,
                 max_per_edge=2):
    """Suites against the grid edges, never more than `max_per_edge` along one
    edge, or None if they do not fit.

    Each suite is a bedroom with a flush bathroom (every bathroom the same
    size, as in _reserve_suites_upright) placed against an edge at a corner,
    at the far end, or beside the previous suite on that edge, with a gap of
    one cell between suites so corridor can pass. Needs no more bathrooms
    than bedrooms."""
    if bath_count > bed_count:
        return None
    avoid = set(avoid or ())
    W, H = max_width, max_height
    kinds = kinds_for(bed_count, bath_count)
    dims = bed_dims(bed_size, kinds, rng)      # bedroom shapes with valid proportions, per kind
    bath_w = max(1, math.ceil(bath_size / next((dims[k][1] for k in (1, 2) if k in dims), 1)))   # bathrooms are as tall as their bedroom
    with_bath = [True] * bath_count + [False] * (bed_count - bath_count)
    rng.shuffle(with_bath)
    count = {"T": 0, "B": 0, "L": 0, "R": 0}
    last = {}                       # edge -> (x, y, w, h) of the latest suite there
    taken, beds, baths = set(), [], []

    def edges_touched(x, y, w, h):
        return [e for e, hit in (("T", y == 0), ("B", y + h == H), ("L", x == 0), ("R", x + w == W)) if hit]

    for has_bath in with_bath:
        bed_w, bed_h = dims[1 if has_bath else 0]
        w = bed_w + (bath_w if has_bath else 0)
        options = []
        for edge in "TBLR":
            ends = ((0, H - bed_h) if edge in "LR" else (0, W - w))
            along = list(ends)
            if edge in last:
                lx, ly, lw, lh = last[edge]
                along += ([ly + lh + 1, ly - 1 - bed_h] if edge in "LR" else [lx + lw + 1, lx - 1 - w])
            for t in along:
                x, y = {"T": (t, 0), "B": (t, H - bed_h), "L": (0, t), "R": (W - w, t)}[edge]
                cells = {(y + i, x + j) for i in range(bed_h) for j in range(w)}
                near = {(r + dr, c + dc) for r, c in cells for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
                if (x >= 0 and y >= 0 and x + w <= W and y + bed_h <= H and not cells & avoid and not near & taken
                        and all(count[e] < max_per_edge for e in edges_touched(x, y, w, bed_h))):
                    options.append((edge, x, y, cells))
        if not options:
            return None
        edge, x, y, cells = rng.choice(options)
        for e in edges_touched(x, y, w, bed_h):
            count[e] += 1
        last[edge] = (x, y, w, bed_h)
        taken |= cells
        bath_left = rng.random() < 0.5
        if x == 0:                       # a suite against the left or right edge keeps its bathroom on the outer
            bath_left = True             # side, so the bathroom is on the building edge too
        elif x + w == W:
            bath_left = False
        bed_x = x + (bath_w if has_bath and bath_left else 0)
        beds.append([(y + i, bed_x + j) for i in range(bed_h) for j in range(bed_w)])
        if has_bath:
            bath_x = x if bath_left else x + bed_w
            baths.append([(y + i, bath_x + j) for i in range(bed_h) for j in range(bath_w)])
    return beds, baths, H, W


def reserve_suites(bed_count, bath_count, bed_size, bath_size,
                   min_buffer=1, min_aspect_ratio=0.30, top_left=(0, 0), avoid=None,
                   max_width=None, max_height=None, rng=None, vary=True):
    """reserve_suites with optional random variety (rng given and vary true).

    Varied layouts: most of the time the suites are placed against the grid
    edges, at most two per edge (_edge_suites); otherwise the whole packing is
    done in a transposed frame (rows and columns swapped) and mapped back, so
    suites stack vertically instead of side by side.
    Flushness and the uniform bathroom size survive both. When the varied
    packing does not fit, the upright one is used."""
    args = (bed_count, bath_count, bed_size, bath_size, min_buffer, min_aspect_ratio, top_left, avoid,
            max_width, max_height)
    if rng is None or not vary or max_width is None or max_height is None:
        return _reserve_suites_upright(*args, rng, vary)
    avoid = set(avoid or ())
    if rng.random() < 0.7:
        placed = _edge_suites(bed_count, bath_count, bed_size, bath_size, min_aspect_ratio, avoid, max_width, max_height, rng)
        if placed is not None:
            return placed
    if rng.random() < 0.5:
        return _reserve_suites_upright(*args, rng, vary)
    flip = lambda cells: {(c, r) for r, c in cells}
    beds, baths, th, tw = _reserve_suites_upright(
        bed_count, bath_count, bed_size, bath_size, min_buffer, min_aspect_ratio,
        (top_left[1], top_left[0]), flip(avoid), max_height, max_width, rng, vary)
    back = lambda fps: [[(c, r) for r, c in fp] for fp in fps]
    beds, baths = back(beds), back(baths)
    cells = [c for fp in beds + baths for c in fp]
    if any(not (0 <= r < max_height and 0 <= c < max_width) or (r, c) in avoid for r, c in cells):
        return _reserve_suites_upright(*args, rng, vary)
    return beds, baths, tw, th
