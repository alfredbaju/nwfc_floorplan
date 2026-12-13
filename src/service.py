"""Generate several candidate buildings in parallel, check each against the
layout rules, and rank them.

This is the layer the API sits on, and it is useful on its own: one request
fans out to N seeds, every result is validated by the independent checker
(constraints.py) and the candidates come back best first.

    from service import generate_best
    results = generate_best(tileset, {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}, num_floors=1,
                            n_candidates=8, seed=0, top_k=3)
    results[0].report.quality_score

Candidate seeds are `seed .. seed + n_candidates - 1`, and each candidate is
exactly what `generate_multi_floor_building(seed=that_seed)` returns, so a
result can always be reproduced from its seed.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import diversity
from parallel import run_parallel
from constraints import BuildingReport, Requirements, validate_building
from floorplan import FloorPlan
from multi_floor import generate_multi_floor_building, plan_shared_grid


def report_rank_key(report: BuildingReport, corridor_max: float):
    """Sort key for one validated building, best first: valid before invalid, then
    fewer hard violations, higher quality score, then less corridor. Shared by the
    API's candidate ranking and the app's "best of N" so both agree on "best"."""
    hard = sum(len(f.hard_violations) for f in report.floors) + len(report.building_violations)
    return (not report.valid, hard, -report.quality_score, corridor_max)


@dataclass
class Candidate:
    seed: int
    floors: list  # multi_floor.FloorResult objects
    plans: List[FloorPlan]
    report: BuildingReport
    time_s: float
    corridor_max: float
    distance: float = 1.0   # to the nearest layout kept before it (1.0 = the first)

    @property
    def signature(self):
        """Room-type grids, for comparing layouts (diversity.layout_distance)."""
        return diversity.signature(self.plans)

    @property
    def rank_key(self):
        """Sort key, best first: valid before invalid, then fewer hard
        violations, higher quality, then less corridor."""
        return report_rank_key(self.report, self.corridor_max)

    def to_dict(self, tileset=None) -> dict:
        """JSON-serialisable view: per-floor room-type grids and room lists."""
        out = {
            "seed": self.seed,
            "valid": self.report.valid,
            "quality": round(self.report.quality_score, 1),
            "generation_time_ms": round(1000 * self.time_s),
            "corridor_max": round(self.corridor_max, 4),
            "distance_to_nearest_other": round(self.distance, 3),
            "hard_violations": [
                {"floor": f.floor_number, "rule": v.constraint, "message": v.message}
                for f in self.report.floors for v in f.hard_violations
            ] + [{"floor": None, "rule": v.constraint, "message": v.message} for v in self.report.building_violations],
            "floors": [],
        }
        for plan in self.plans:
            grid = [[""] * plan.cols for _ in range(plan.rows)]
            for room in plan.rooms:
                for r, c in room.cells:
                    grid[r][c] = room.type
            out["floors"].append({"floor": plan.floor_number, "rows": plan.rows, "cols": plan.cols,
                                  "room_types": grid, "rooms": plan.to_dict()["rooms"]})
        return out


# ---- process-pool workers (used by the API: a threaded host cannot fork) ----

_WORKER_TILESET = None


def init_worker(tileset_path: str) -> None:
    """Pool initializer: load the tileset once per worker process."""
    global _WORKER_TILESET
    from tileset import Tileset
    _WORKER_TILESET = Tileset.load(tileset_path)


def _warm_remote(room_counts, num_floors, time_budget=None):
    return plan_shared_grid(_WORKER_TILESET, num_floors, room_counts, time_budget=time_budget)


def _one_remote(room_counts, num_floors, seed):
    return _one(_WORKER_TILESET, room_counts, num_floors, seed)


def _one(tileset, room_counts: Dict[str, int], num_floors: int, seed: int):
    t0 = time.perf_counter()
    try:
        floors = generate_multi_floor_building(tileset, num_floors=num_floors, room_counts=room_counts, seed=seed)
    except Exception:
        return seed, None, time.perf_counter() - t0
    return seed, floors, time.perf_counter() - t0


def _generate_batch(tileset, room_counts: Dict[str, int], num_floors: int = 1, n_candidates: int = 8,
                    seed: int = 0, workers: Optional[int] = None,
                    requirements: Optional[Requirements] = None, executor=None,
                    deadline: Optional[float] = None, group=None) -> List[Candidate]:
    """Generate `n_candidates` buildings in parallel and return them ranked,
    best first. Candidates whose generation failed outright are dropped.

    By default candidates run on fork workers (single-threaded callers). A
    threaded host (an API server) passes `executor`: a ProcessPoolExecutor
    whose workers were started with `init_worker`."""
    if executor is not None:
        # one worker does the one-off grid search; the rest read its cache file
        import concurrent.futures as cf
        left = (lambda: None) if deadline is None else (lambda: max(0.0, deadline - time.monotonic()))

        def submit(fn, *args):
            # a killable executor stops the task at the deadline (and frees its worker); a plain one cannot
            try:
                return executor.submit(fn, *args, deadline=deadline, group=group)
            except TypeError:
                return executor.submit(fn, *args)
        warm = submit(_warm_remote, room_counts, num_floors, None if deadline is None else min(20.0, left()))
        try:
            warm.result(timeout=left())
        except cf.TimeoutError:
            warm.cancel()
            return []
        except Exception:   # the worker died or the search failed: no candidate
            return []
        futures = [submit(_one_remote, room_counts, num_floors, seed + i) for i in range(n_candidates)]
        done, pending = cf.wait(futures, timeout=left())
        for f in pending:
            f.cancel()   # candidates not started are dropped (a killable executor also stops one that is running)
        results = [f.result() for f in futures if f in done and not f.cancelled() and f.exception() is None]
    else:
        workers = workers if workers is not None else max(1, min(8, os.cpu_count() or 1))
        # Do the one-off grid search here, once, so workers start from the cache.
        plan_shared_grid(tileset, num_floors, room_counts)
        jobs = [(tileset, room_counts, num_floors, seed + i) for i in range(n_candidates)]
        results = run_parallel(_one, jobs, workers=workers)
    candidates: List[Candidate] = []
    for cand_seed, floors, elapsed in results:
        if floors is None:
            continue
        plans = [FloorPlan.from_grid(f.grid, tileset, f.floor_number) for f in floors]
        report = validate_building(plans, room_counts, requirements)
        corridor = max(p.share_of("COR", "ENT") for p in plans)
        candidates.append(Candidate(cand_seed, floors, plans, report, elapsed, corridor))
    candidates.sort(key=lambda c: (c.rank_key, c.seed))
    return candidates


def generate_best(tileset, room_counts: Dict[str, int], num_floors: int = 1, n_candidates: int = 8,
                  seed: int = 0, top_k: int = 1, workers: Optional[int] = None,
                  requirements: Optional[Requirements] = None, min_distance: float = 0.0) -> List[Candidate]:
    """The `top_k` best of `n_candidates` generated buildings (pairwise at least
    `min_distance` apart when that is set)."""
    return generate_candidates(tileset, room_counts, num_floors, n_candidates, seed, workers, requirements,
                               min_distance=min_distance, want=top_k)[:top_k]


def select_distinct(ranked: List[Candidate], min_distance: float, known=(), kept: Optional[List[Candidate]] = None):
    """Walk `ranked` (best first) and keep a candidate only if its layout is at
    least `min_distance` away from every layout in `known` and every one
    already kept. Returns (kept, rejected)."""
    kept = list(kept or [])
    rejected = []
    taken = list(known) + [c.signature for c in kept]
    for cand in ranked:
        sig = cand.signature
        d = diversity.nearest_distance(sig, taken)
        if d < min_distance:
            rejected.append(cand)
            continue
        cand.distance = d
        kept.append(cand)
        taken.append(sig)
    return kept, rejected


def generate_candidates(tileset, room_counts: Dict[str, int], num_floors: int = 1, n_candidates: int = 8,
                        seed: int = 0, workers: Optional[int] = None,
                        requirements: Optional[Requirements] = None, executor=None,
                        min_distance: float = 0.0, known=(), want: Optional[int] = None,
                        max_rounds: int = 4, deadline: Optional[float] = None,
                        relax: bool = False, stats: Optional[dict] = None) -> List[Candidate]:
    """Generate `n_candidates` buildings in parallel and return them ranked,
    best first. Candidates whose generation failed outright are dropped.

    min_distance > 0 makes the result distinct: a candidate is dropped when its
    layout (diversity.layout_distance) is closer than that to a better-ranked one
    or to any signature in `known` (layouts already shown). If fewer than `want`
    (default `n_candidates`) distinct buildings remain, further batches with new
    seeds are generated, up to `max_rounds` batches in all; fewer may come back
    when the request admits few different layouts. min_distance=0 keeps every
    candidate, as before.

    relax=True: when not one candidate is `min_distance` away from the layouts
    in `known` (a small request has few visibly different layouts, and they
    run out), the most different candidate that is not identical to a known
    layout (mirror images count as identical) is returned instead of nothing;
    its `distance` says how different it is. `stats`, when given, receives
    `generated`: how many candidates were produced in all."""
    group = object()   # one scheduling group per request (see killable_pool)
    batch = _generate_batch(tileset, room_counts, num_floors, n_candidates, seed, workers, requirements, executor, deadline, group)
    everything = list(batch)
    if stats is not None:
        stats["generated"] = len(everything)
    if min_distance <= 0:
        return batch
    want = n_candidates if want is None else want
    kept, _ = select_distinct(batch, min_distance, known)
    rounds, next_seed = 1, seed + n_candidates
    while len(kept) < want and rounds < max_rounds and (deadline is None or time.monotonic() < deadline):
        more = _generate_batch(tileset, room_counts, num_floors, n_candidates, next_seed, workers, requirements, executor, deadline, group)
        everything += more
        if stats is not None:
            stats["generated"] = len(everything)
        next_seed += n_candidates
        rounds += 1
        # re-rank everything so the best layouts win a contested spot
        pool = sorted(kept + more, key=lambda c: (c.rank_key, c.seed))
        kept, _ = select_distinct(pool, min_distance, known)
    if relax and not kept and everything:
        # max() keeps the first of equals: the best-ranked of the most different
        everything.sort(key=lambda c: (c.rank_key, c.seed))
        best = max(everything, key=lambda c: diversity.nearest_distance(c.signature, known))
        d = diversity.nearest_distance(best.signature, known)
        if d > 0:
            best.distance = d
            kept = [best]
    return kept
