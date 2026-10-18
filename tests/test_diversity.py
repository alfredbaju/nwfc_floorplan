"""Layout distance and history (src/diversity.py)."""
from diversity import LayoutHistory, layout_distance, nearest_distance

A = ((("BED", "BED", "COR", "LIV"), ("BED", "BED", "COR", "LIV"), ("KIT", "COR", "COR", "COR")),)


def mirror_rows(sig):
    return tuple(tuple(floor[::-1]) for floor in sig)


def mirror_cols(sig):
    return tuple(tuple(tuple(reversed(row)) for row in floor) for floor in sig)


def test_identical_is_zero():
    assert layout_distance(A, A) == 0.0


def test_mirror_images_are_the_same_layout():
    assert layout_distance(A, mirror_rows(A)) == 0.0
    assert layout_distance(A, mirror_cols(A)) == 0.0


def test_distance_is_share_of_differing_cells():
    b = ((("BED", "BED", "COR", "LIV"), ("BED", "BED", "COR", "LIV"), ("KIT", "COR", "COR", "BED")),)
    assert abs(layout_distance(A, b) - 1 / 12) < 1e-9


def test_symmetric_and_bounded():
    b = ((("LIV", "COR", "BED", "BED"), ("LIV", "COR", "KIT", "KIT"), ("COR", "COR", "COR", "BED")),)
    assert layout_distance(A, b) == layout_distance(b, A)
    assert 0.0 <= layout_distance(A, b) <= 1.0


def test_different_shapes_are_entirely_different():
    assert layout_distance(A, ((("BED",),),)) == 1.0


def test_nearest_distance_and_empty():
    assert nearest_distance(A, []) == 1.0
    assert nearest_distance(A, [A]) == 0.0


def test_history_is_per_key_and_bounded():
    h = LayoutHistory(limit=2)
    for _ in range(3):
        h.add("k", A)
    assert len(h.get("k")) == 2 and h.get("other") == []
    h.clear("k")
    assert h.get("k") == []
