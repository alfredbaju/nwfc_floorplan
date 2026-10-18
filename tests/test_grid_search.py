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
    monkeypatch.setenv("NWFC_NO_PREBUILT", "1")   # these tests are about the search itself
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
    smallest_allowed = zoning.GRID_CELLS_PER_MAIN_ROOM * (COUNTS[0]["BED"] + 2)
    assert grid[0] * grid[1] <= 2 * max(A0 * B0, smallest_allowed)  # a small request never gets a huge grid


def test_threaded_host_searches_in_a_child_process_and_gets_the_same_grid():
    from tileset import Tileset
    compat = Tileset.load("data/tileset_core.json").is_room_compatible
    expected = zoning.choose_shared_grid(COUNTS, compat=compat, workers=1)
    zoning._GRID_CHOICE_CACHE.clear()
    # the on-disk entry from above would be a cache hit: start clean
    import os
    os.remove(zoning._GRID_CACHE_FILE)
    stop = threading.Event()
    helper = threading.Thread(target=stop.wait, daemon=True)
    helper.start()                       # this process is now threaded: no forking allowed
    try:
        assert zoning.choose_shared_grid(COUNTS, compat=compat, workers=2) == expected
    finally:
        stop.set()
    assert zoning._load_grid_cache()[zoning._grid_cache_key(COUNTS)] == list(expected)


def test_prebuilt_grids_cover_common_requests(monkeypatch):
    monkeypatch.delenv("NWFC_NO_PREBUILT")
    from multi_floor import distribute_rooms_across_floors
    for floors, request in [(1, {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}),
                            (3, {"BED": 5, "BATH": 5, "KIT": 1, "LIV": 1, "BALC": 2})]:
        per_floor = [dict(c, **({"STAIR": 1} if floors > 1 else {}))
                     for c in distribute_rooms_across_floors(request, floors)]
        assert zoning._grid_cache_key(per_floor) in zoning._load_grid_cache()
