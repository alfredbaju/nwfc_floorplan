"""Run a function over a list of jobs, optionally across processes."""

from __future__ import annotations

from typing import Callable, List, Sequence


def run_parallel(fn: Callable, jobs: Sequence[tuple], workers: int = 1) -> List:
    """Apply `fn(*job)` to every job, in order, optionally across fork
    workers. Falls back to sequential when forking is unavailable or unsafe.

    "fork" workers do not re-import (and so re-run) the calling script the way
    "spawn"/"forkserver" do, which matters for scripts without a main guard,
    and they inherit warmed-up caches. Forking is only safe from a
    single-threaded process, so in a threaded host (e.g. Streamlit, or an
    ASGI server) the jobs simply run one after another."""
    jobs = list(jobs)
    if workers > 1 and len(jobs) > 1:
        try:
            import concurrent.futures as cf
            import multiprocessing as mp
            import threading
            if "fork" in mp.get_all_start_methods() and threading.active_count() == 1:
                with cf.ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork")) as pool:
                    futures = [pool.submit(fn, *job) for job in jobs]
                    return [f.result() for f in futures]
        except Exception:
            pass
    return [fn(*job) for job in jobs]
