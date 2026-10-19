"""Varied suite packing (dense_placement.reserve_suites) must never break the
bedroom-bathroom rule: every bathroom flush against a full side of a bedroom,
all bathrooms the same size, nothing overlapping or outside the grid."""
import random

import pytest

import dense_placement as dp

H, W = 9, 12


def box(cells):
    rows, cols = [r for r, _ in cells], [c for _, c in cells]
    return min(rows), max(rows), min(cols), max(cols)


def flush(a, b):
    ar0, ar1, ac0, ac1 = a
    br0, br1, bc0, bc1 = b
    return ((ar0, ar1) == (br0, br1) and (ac1 + 1 == bc0 or bc1 + 1 == ac0)) or \
           ((ac0, ac1) == (bc0, bc1) and (ar1 + 1 == br0 or br1 + 1 == ar0))


@pytest.mark.parametrize("beds, baths", [(2, 2), (3, 3), (4, 4), (3, 2), (5, 3)])
def test_every_variant_keeps_bathrooms_flush_uniform_and_inside(beds, baths):
    for seed in range(150):
        rng = random.Random(seed)
        avoid = {(0, 0), (0, 1), (1, 0)}
        bed_fps, bath_fps, _, _ = dp.reserve_suites(beds, baths, 6, 2, avoid=avoid, max_width=W, max_height=H, rng=rng)
        if len(bed_fps) != beds or len(bath_fps) != baths:
            continue   # does not fit this grid: the planner rejects it
        cells = [c for fp in bed_fps + bath_fps for c in fp]
        assert len(cells) == len(set(cells)) and not set(cells) & avoid
        assert all(0 <= r < H and 0 <= c < W for r, c in cells)
        for fp in bed_fps + bath_fps:
            r0, r1, c0, c1 = box(fp)
            assert len(fp) == (r1 - r0 + 1) * (c1 - c0 + 1)          # solid rectangle
        assert len({tuple(sorted((box(f)[1] - box(f)[0], box(f)[3] - box(f)[2]))) for f in bath_fps}) == 1
        bed_boxes = [box(f) for f in bed_fps]
        assert all(any(flush(box(b), bb) for bb in bed_boxes) for b in bath_fps)


def test_without_rng_packing_is_the_plain_deterministic_one():
    a = dp.reserve_suites(3, 2, 6, 2, max_width=W, max_height=H)
    assert a == dp.reserve_suites(3, 2, 6, 2, max_width=W, max_height=H)


# (six suites at two per edge do not fit this grid; the planner then uses the plain packing)
@pytest.mark.parametrize("beds, baths", [(2, 1), (3, 3), (4, 4), (5, 3)])
def test_edge_placement_puts_at_most_two_suites_on_an_edge_and_stays_flush(beds, baths):
    fitted = 0
    for seed in range(60):
        placed = dp._edge_suites(beds, baths, 6, 2, 0.30, {(0, 0), (0, 1), (1, 0)}, W, H, random.Random(seed))
        if placed is None:
            continue
        fitted += 1
        bed_fps, bath_fps, _, _ = placed
        assert len(bed_fps) == beds and len(bath_fps) == baths
        cells = [c for fp in bed_fps + bath_fps for c in fp]
        assert len(cells) == len(set(cells)) and not set(cells) & {(0, 0), (0, 1), (1, 0)}
        assert all(0 <= r < H and 0 <= c < W for r, c in cells)
        assert len({tuple(sorted((box(f)[1] - box(f)[0], box(f)[3] - box(f)[2]))) for f in bath_fps}) == 1
        bed_boxes = [box(f) for f in bed_fps]
        assert all(any(flush(box(b), bb) for bb in bed_boxes) for b in bath_fps)
        per_edge = dict.fromkeys("TBLR", 0)
        for bed in bed_fps:
            zone = set(bed)
            for bath in bath_fps:
                if any((r + dr, c + dc) in bath for r, c in bed for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    zone |= set(bath)
            for edge, hit in (("T", any(r == 0 for r, _ in zone)), ("B", any(r == H - 1 for r, _ in zone)),
                              ("L", any(c == 0 for _, c in zone)), ("R", any(c == W - 1 for _, c in zone))):
                per_edge[edge] += hit
        assert max(per_edge.values()) <= 2
    assert fitted > 0


def test_edge_placement_declines_when_there_are_more_bathrooms_than_bedrooms():
    assert dp._edge_suites(2, 3, 6, 2, 0.30, set(), W, H, random.Random(0)) is None


def test_bedroom_ratio_limits():
    assert dp.bedroom_ratio_ok(5, 4) and dp.bedroom_ratio_ok(4, 5)       # 1.25, either way round
    assert dp.bedroom_ratio_ok(3, 2) and dp.bedroom_ratio_ok(10, 15)     # 1.5
    assert not dp.bedroom_ratio_ok(6, 5) and not dp.bedroom_ratio_ok(4, 4) and not dp.bedroom_ratio_ok(7, 4)
    assert not dp.bedroom_ratio_ok(0, 5)


@pytest.mark.parametrize("kinds", [(0,), (1,), (2,), (1, 0), (2, 1), (2, 1, 0)])
def test_bed_dims_are_always_proportion_valid_never_smaller_than_planned_and_share_a_height(kinds):
    for size in range(1, 61):
        planned = dp.bed_dims(size, kinds)
        for rng in [None] + [random.Random(seed) for seed in range(25)]:
            dims = dp.bed_dims(size, kinds, rng)
            assert set(dims) == set(kinds)
            for kind, (w, h) in dims.items():
                assert dp.bedroom_ratio_ok(3 * h + 1, 3 * w + 1 - kind), (size, kind, w, h)
                assert w * h >= planned[kind][0] * planned[kind][1]
                assert rng is None or w * h <= dp.SHAPE_AREA_SLACK * planned[kind][0] * planned[kind][1] + 1e-9
            if 1 in dims and 2 in dims:
                assert dims[1][1] == dims[2][1]      # bathrooms are as tall as their bedroom: one height, one size


def test_kinds_for_counts():
    assert dp.kinds_for(3, 3) == (1,)
    assert dp.kinds_for(3, 2) == (1, 0)
    assert dp.kinds_for(3, 0) == (0,)
    assert dp.kinds_for(2, 3) == (2, 1)
    assert dp.kinds_for(2, 4) == (2,)


@pytest.mark.parametrize("beds, baths", [(2, 1), (3, 3), (3, 0), (4, 4), (5, 3), (2, 3)])
def test_packed_bedrooms_have_valid_tile_proportions(beds, baths):
    """Whatever the packing, a bedroom's finished size (3h+1 x 3w+1 tiles, less a column per bathroom
    beside it) is within 1.25 to 1.5."""
    checked = 0
    for seed in range(40):
        placed = dp.reserve_suites(beds, baths, 8, 2, avoid=set(), max_width=14, max_height=12, rng=random.Random(seed))
        bed_fps, bath_fps = placed[0], placed[1]
        if len(bed_fps) != beds:
            continue
        for bed in bed_fps:
            r0, r1, c0, c1 = box(bed)
            h, w = r1 - r0 + 1, c1 - c0 + 1
            lost_rows = lost_cols = 0
            for bath in bath_fps:
                if any(abs(r - rb) + abs(c - cb) == 1 for r, c in bed for rb, cb in bath):
                    if box(bath)[:2] == (r0, r1):
                        lost_cols += 1     # beside the bedroom: it takes a column of tiles
                    else:
                        lost_rows += 1     # above or below (a rotated suite): it takes a row
            assert dp.bedroom_ratio_ok(3 * h + 1 - lost_rows, 3 * w + 1 - lost_cols), (seed, h, w, lost_rows, lost_cols)
            checked += 1
    assert checked


@pytest.mark.parametrize("beds, baths", [(2, 2), (3, 3), (4, 4)])
def test_edge_suites_keep_their_bathroom_on_the_outer_side(beds, baths):
    """A suite against the left or right edge has its bathroom between the bedroom and that edge, so the
    bathroom is on the building edge too (a suite along the top or bottom edge is on it whole)."""
    checked = 0
    for seed in range(80):
        placed = dp._edge_suites(beds, baths, 6, 2, 0.30, set(), W, H, random.Random(seed))
        if placed is None:
            continue
        for bath in placed[1]:
            r0, r1, c0, c1 = box(bath)
            assert r0 == 0 or r1 == H - 1 or c0 == 0 or c1 == W - 1, (seed, box(bath))
            checked += 1
    assert checked
