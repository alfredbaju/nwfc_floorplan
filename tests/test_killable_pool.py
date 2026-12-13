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
