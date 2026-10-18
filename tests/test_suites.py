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
