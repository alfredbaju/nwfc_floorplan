"""KillableExecutor: tasks that can be stopped at a deadline (used by the REST API)."""
import time

import pytest

from killable_pool import KillableExecutor


def add(a, b):
    return a + b


def sleepy(seconds):
    time.sleep(seconds)
    return "done"


def boom():
    raise ValueError("nope")


@pytest.fixture(scope="module")
def pool():
    ex = KillableExecutor(2)
    yield ex
    ex.shutdown(wait=True)


def test_runs_tasks_and_returns_results(pool):
    futures = [pool.submit(add, i, 10) for i in range(5)]
    assert [f.result(timeout=30) for f in futures] == [10, 11, 12, 13, 14]


def test_a_failing_task_reports_and_the_worker_lives_on(pool):
    with pytest.raises(RuntimeError, match="ValueError"):
        pool.submit(boom).result(timeout=30)
    assert pool.submit(add, 1, 2).result(timeout=30) == 3


def test_a_running_task_is_stopped_at_its_deadline_and_the_worker_is_freed(pool):
    t0 = time.monotonic()
    slow = [pool.submit(sleepy, 30, deadline=time.monotonic() + 1.0) for _ in range(2)]   # both workers busy
    for f in slow:
        with pytest.raises(TimeoutError):
            f.result(timeout=15)
    assert time.monotonic() - t0 < 10          # not 30 s
    assert pool.killed >= 2
    # both workers were replaced and work again
    assert [pool.submit(add, 1, 1).result(timeout=30) for _ in range(3)] == [2, 2, 2]


def test_a_task_whose_deadline_passed_before_it_started_is_dropped(pool):
    blocker = [pool.submit(sleepy, 2) for _ in range(2)]            # occupy both workers for 2 s
    late = pool.submit(add, 1, 1, deadline=time.monotonic() + 0.3)   # its deadline passes while it waits
    with pytest.raises(TimeoutError):
        late.result(timeout=15)
    assert [b.result(timeout=15) for b in blocker] == ["done", "done"]


def test_a_cancelled_task_is_skipped(pool):
    blocker = [pool.submit(sleepy, 1) for _ in range(2)]
    queued = pool.submit(add, 5, 5)
    assert queued.cancel()
    for b in blocker:
        b.result(timeout=15)
    assert pool.submit(add, 2, 2).result(timeout=30) == 4


def test_waiting_tasks_are_served_round_robin_over_groups():
    """A group that queued many tasks does not keep a later, small group waiting behind all of them."""
    ex = KillableExecutor(1)
    try:
        ex.submit(sleepy, 1.0).result(timeout=30)            # warm the worker up
        busy = ex.submit(sleepy, 1.0, group="a")             # occupies the only worker
        many = [ex.submit(sleepy, 0.5, group="a") for _ in range(6)]   # 3 s of work queued by group "a"
        time.sleep(0.2)
        t0 = time.monotonic()
        small = ex.submit(add, 1, 1, group="b")
        assert small.result(timeout=30) == 2
        assert time.monotonic() - t0 < 2.5                    # served after one of a's tasks, not after all six
        busy.result(timeout=30)
        for f in many:
            f.cancel()
    finally:
        ex.shutdown(wait=True)


def test_the_request_that_has_used_least_is_served_first():
    """Two requests with many queued tasks keep both workers busy; a small request that arrives later is served at the next free
    worker (it has used no worker time), not after the tasks the big ones have queued."""
    ex = KillableExecutor(2)
    try:
        ex.submit(add, 1, 1).result(timeout=60)              # warm the workers up
        many = [ex.submit(sleepy, 1.0, group=f"big{i % 2}") for i in range(20)]   # 10 s of work, two requests
        time.sleep(0.3)
        t0 = time.monotonic()
        assert ex.submit(add, 3, 4, group="small").result(timeout=30) == 7
        assert time.monotonic() - t0 < 1.6                    # at the first free worker (about 0.7 s)
        for f in many:
            f.cancel()
    finally:
        ex.shutdown(wait=True)


def test_a_task_hogging_every_worker_is_stopped_for_a_waiting_request():
    """Both workers busy with long tasks of one request: a second request waits, then a hog is stopped so it can run."""
    from killable_pool import Preempted
    ex = KillableExecutor(2, hog_seconds=1.0, starve_seconds=0.5)
    try:
        ex.submit(add, 1, 1).result(timeout=60)              # warm the workers up
        hogs = [ex.submit(sleepy, 30, group="slow") for _ in range(2)]
        time.sleep(0.3)
        t0 = time.monotonic()
        small = ex.submit(add, 20, 22, group="ordinary")
        assert small.result(timeout=30) == 42
        assert time.monotonic() - t0 < 10                    # not after the 30 s the hogs would have taken
        assert ex.preempted == 1
        stopped = [h for h in hogs if h.done()]
        assert len(stopped) == 1 and isinstance(stopped[0].exception(), Preempted)
        assert not [h for h in hogs if not h.done()][0].cancelled()   # the other one keeps running
        for h in hogs:
            h.cancel()
    finally:
        ex.shutdown(wait=True)


def test_an_ordinary_task_is_not_stopped_when_nobody_waits():
    ex = KillableExecutor(2, hog_seconds=0.5, starve_seconds=0.2)
    try:
        assert ex.submit(sleepy, 1.5, group="only").result(timeout=30) == "done"
        assert ex.preempted == 0
    finally:
        ex.shutdown(wait=True)
