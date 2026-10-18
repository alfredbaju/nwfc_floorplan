"""The one-off grid search must give the same answer every time and must not
leave threads behind (a lingering pool thread used to make the next search in
the same process fall back to running sequentially, five times slower)."""
import threading

import pytest

import zoning

COUNTS = [{"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}]


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(zoning, "_GRID_CACHE_FILE", str(tmp_path / "grid_cache.json"))
    zoning._GRID_CHOICE_CACHE.clear()
    yield
    zoning._GRID_CHOICE_CACHE.clear()


def _cold_search(workers):
    zoning._GRID_CHOICE_CACHE.clear()
    return zoning.choose_shared_grid(COUNTS, workers=workers)


def test_same_answer_every_time_and_regardless_of_workers():
    first = _cold_search(workers=2)
    assert first == _cold_search(workers=2) == _cold_search(workers=1)


def test_no_threads_left_behind():
    before = threading.active_count()
    _cold_search(workers=2)
    assert threading.active_count() == before


def test_result_is_cached_in_memory_and_on_disk(tmp_path):
    grid = _cold_search(workers=1)
    assert zoning.choose_shared_grid(COUNTS, workers=1) == grid  # memory
    zoning._GRID_CHOICE_CACHE.clear()
    assert list(zoning._load_grid_cache().values()) == [list(grid)]  # disk
    assert zoning.choose_shared_grid(COUNTS, workers=1) == grid


def test_search_has_a_deterministic_area_bound():
    grid = _cold_search(workers=1)
    A0, B0 = (max(v) for v in zip(*[zoning.compute_room_sizes_and_grid(c)[:2] for c in COUNTS]))
    assert grid[0] * grid[1] <= 2 * A0 * B0  # a small request never gets a huge grid
