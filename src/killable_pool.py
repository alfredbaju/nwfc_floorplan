"""A process pool whose tasks can be stopped at a deadline.

``concurrent.futures.ProcessPoolExecutor`` cannot stop a task that is already running: a request that timed out keeps
its worker busy, and later requests queue behind it. ``KillableExecutor`` has the same ``submit`` -> ``Future`` shape
plus a per-task ``deadline`` (``time.monotonic()``): a task not started by then is dropped, a task still running is
stopped by killing its worker process, which is replaced. The future then fails with ``TimeoutError``. Used by the
REST API, so every request really is answered (and its workers freed) within its time limit.

Fair sharing under overload, in two steps. (1) A free worker serves the waiting request that has had the least worker time so far
(finished tasks plus the running ones): a small request is served at the next free worker, however many tasks a big one has queued.
(2) When every worker is busy and a request has had no worker at all for ``starve_seconds``, the task that has run longest (and for at
least ``hog_seconds``) is stopped so the waiting request gets its turn. Ordinary tasks finish well inside ``hog_seconds``, so only a
task that is hogging a worker is stopped.

Workers are spawned (a threaded host cannot fork) and run the module-level ``initializer`` once.
"""

from __future__ import annotations

import concurrent.futures as cf
import multiprocessing as mp
import collections
import threading
import time
from typing import Callable, Optional


class Preempted(TimeoutError):
    """The task was stopped to give a waiting request its turn (it had run for ``hog_seconds`` or more)."""


def _worker_loop(conn, initializer, initargs):
    if initializer is not None:
        initializer(*initargs)
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        fn, args = msg
        try:
            conn.send(("ok", fn(*args)))
        except BaseException as exc:   # noqa: BLE001 - reported to the caller, the worker lives on
            try:
                conn.send(("err", f"{type(exc).__name__}: {str(exc)[:200]}"))
            except Exception:
                return


class _Proc:
    def __init__(self, ctx, initializer, initargs):
        self.conn, child = ctx.Pipe()
        self.process = ctx.Process(target=_worker_loop, args=(child, initializer, initargs), daemon=True)
        self.process.start()
        child.close()

    def kill(self):
        try:
            self.process.terminate()
            self.process.join(1.0)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(1.0)
        except (OSError, ValueError):
            pass
        try:
            self.conn.close()
        except OSError:
            pass


class KillableExecutor:
    def __init__(self, max_workers: int, initializer: Optional[Callable] = None, initargs: tuple = (),
                 hog_seconds: float = 25.0, starve_seconds: float = 2.0):
        self.max_workers = max_workers
        self.hog_seconds, self.starve_seconds = hog_seconds, starve_seconds
        self._running: dict = {}      # supervisor index -> [group, started, preempt flag]
        self.preempted = 0            # tasks stopped to let a waiting request run (for tests and monitoring)
        self._ctx = mp.get_context("spawn")
        self._initializer, self._initargs = initializer, initargs
        self._cv = threading.Condition()
        self._groups: "collections.OrderedDict" = collections.OrderedDict()   # group -> queued tasks, least-served group first
        self._served: dict = {}       # group -> worker seconds used by its finished tasks
        self._closed = False
        self.killed = 0   # tasks stopped at their deadline (for tests and monitoring)
        self._threads = [threading.Thread(target=self._supervise, args=(i,), daemon=True, name=f"killable-{i}")
                         for i in range(max_workers)]
        for t in self._threads:
            t.start()

    def submit(self, fn: Callable, *args, deadline: Optional[float] = None, group=None) -> cf.Future:
        """Run ``fn(*args)`` in a worker; stop it at ``deadline`` (time.monotonic()). ``fn`` must be picklable.

        Waiting tasks are served over ``group`` (one group per request), least worker time used so far first, so a
        request that queues many tasks cannot keep a small one waiting behind all of them."""
        fut: cf.Future = cf.Future()
        with self._cv:
            if self._closed:
                raise RuntimeError("the executor is shut down")
            self._groups.setdefault(group, collections.deque()).append((fut, fn, args, deadline, time.monotonic(), group))
            self._cv.notify()
        return fut

    def _take(self):
        with self._cv:
            while True:
                if self._closed:
                    return None
                if self._groups:
                    now = time.monotonic()

                    def used(k):
                        return self._served.get(k, 0.0) + sum(now - r[1] for r in self._running.values() if r[0] is k)
                    key = min(self._groups, key=used)   # ties: the group that has waited longest (insertion order)
                    tasks = self._groups[key]
                    item = tasks.popleft()
                    if not tasks:
                        del self._groups[key]
                    return item
                self._cv.wait()

    def _flag_victim(self):
        """If a request is starving, mark the longest-running task (over ``hog_seconds``) to be stopped."""
        now = time.monotonic()
        with self._cv:
            if not self._groups or any(r[2] for r in self._running.values()):
                return
            running_groups = [r[0] for r in self._running.values()]
            starving = any(q and now - q[0][4] >= self.starve_seconds and not any(g is k for g in running_groups)
                           for k, q in self._groups.items())
            if not starving or len(self._running) < self.max_workers:
                return
            old = [r for r in self._running.values() if now - r[1] >= self.hog_seconds]
            if old:
                min(old, key=lambda r: r[1])[2] = True

    def _new(self) -> _Proc:
        return _Proc(self._ctx, self._initializer, self._initargs)

    def _supervise(self, index: int = 0):
        proc = self._new()
        try:
            while True:
                item = self._take()
                if item is None:
                    return
                fut, fn, args, deadline, _enqueued, group = item
                if not fut.set_running_or_notify_cancel():
                    continue   # cancelled before it started
                if deadline is not None and time.monotonic() >= deadline:
                    fut.set_exception(TimeoutError("deadline passed before the task started"))
                    continue
                try:
                    proc.conn.send((fn, args))
                except (OSError, ValueError, BrokenPipeError):
                    proc.kill()
                    proc = self._new()
                    fut.set_exception(RuntimeError("worker unavailable"))
                    continue
                entry = [group, time.monotonic(), False]
                with self._cv:
                    self._running[index] = entry
                result = None
                while result is None:
                    self._flag_victim()
                    if entry[2]:
                        result = ("preempted", None)
                    elif proc.conn.poll(0.1):
                        try:
                            result = proc.conn.recv()
                        except (EOFError, OSError):
                            result = ("dead", "worker died")
                    elif not proc.process.is_alive():
                        result = ("dead", "worker died")
                    elif deadline is not None and time.monotonic() >= deadline:
                        result = ("timeout", None)
                with self._cv:
                    self._running.pop(index, None)
                    self._served[group] = self._served.get(group, 0.0) + (time.monotonic() - entry[1])
                    if len(self._served) > 512:   # forget requests that have nothing queued or running
                        live = {id(k) for k in self._groups} | {id(r[0]) for r in self._running.values()}
                        self._served = {k: v for k, v in self._served.items() if id(k) in live}
                kind = result[0]
                if kind == "ok":
                    fut.set_result(result[1])
                elif kind == "err":   # the task raised; the worker is fine
                    fut.set_exception(RuntimeError(result[1]))
                else:                 # stopped at the deadline, or died: replace the worker
                    if kind == "timeout":
                        self.killed += 1
                        fut.set_exception(TimeoutError("stopped at the deadline"))
                    elif kind == "preempted":
                        self.preempted += 1
                        fut.set_exception(Preempted("stopped to let a waiting request run"))
                    else:
                        fut.set_exception(RuntimeError(result[1]))
                    proc.kill()
                    if not self._closed:
                        proc = self._new()
        finally:
            proc.kill()

    def shutdown(self, wait: bool = False, cancel_futures: bool = True):
        with self._cv:
            self._closed = True
            if cancel_futures:
                for tasks in self._groups.values():
                    for item in tasks:
                        item[0].cancel()
            self._groups.clear()
            self._cv.notify_all()
        if wait:
            for t in self._threads:
                t.join(5.0)
