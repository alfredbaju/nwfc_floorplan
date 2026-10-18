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
    scattered = 0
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
        scattered += any(box(f)[0] > H // 2 for f in bed_fps) and any(box(f)[1] < H // 2 for f in bed_fps)
    if beds >= 2 and baths <= beds:
        assert scattered > 0   # the scatter mode does occur


def test_without_rng_packing_is_the_plain_deterministic_one():
    a = dp.reserve_suites(3, 2, 6, 2, max_width=W, max_height=H)
    assert a == dp.reserve_suites(3, 2, 6, 2, max_width=W, max_height=H)
