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
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from parallel import run_parallel
from constraints import BuildingReport, Requirements, validate_building
from floorplan import FloorPlan
from multi_floor import generate_multi_floor_building, plan_shared_grid


@dataclass
class Candidate:
    seed: int
    floors: list  # multi_floor.FloorResult objects
    plans: List[FloorPlan]
    report: BuildingReport
    time_s: float
    corridor_max: float

    @property
    def rank_key(self):
        """Sort key, best first: valid before invalid, then fewer hard
        violations, higher quality, then less corridor."""
        hard = sum(len(f.hard_violations) for f in self.report.floors) + len(self.report.building_violations)
        return (not self.report.valid, hard, -self.report.quality_score, self.corridor_max)

    def to_dict(self, tileset=None) -> dict:
        """JSON-serialisable view: per-floor room-type grids and room lists."""
        out = {
            "seed": self.seed,
            "valid": self.report.valid,
            "quality": round(self.report.quality_score, 1),
            "generation_time_ms": round(1000 * self.time_s),
            "corridor_max": round(self.corridor_max, 4),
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


def _warm_remote(room_counts, num_floors):
    return plan_shared_grid(_WORKER_TILESET, num_floors, room_counts)


def _one_remote(room_counts, num_floors, seed):
    return _one(_WORKER_TILESET, room_counts, num_floors, seed)


def _one(tileset, room_counts: Dict[str, int], num_floors: int, seed: int):
    t0 = time.perf_counter()
    try:
        floors = generate_multi_floor_building(tileset, num_floors=num_floors, room_counts=room_counts, seed=seed)
    except Exception:
        return seed, None, time.perf_counter() - t0
    return seed, floors, time.perf_counter() - t0


def generate_candidates(tileset, room_counts: Dict[str, int], num_floors: int = 1, n_candidates: int = 8,
                        seed: int = 0, workers: Optional[int] = None,
                        requirements: Optional[Requirements] = None, executor=None) -> List[Candidate]:
    """Generate `n_candidates` buildings in parallel and return them ranked,
    best first. Candidates whose generation failed outright are dropped.

    By default candidates run on fork workers (single-threaded callers). A
    threaded host (an API server) passes `executor`: a ProcessPoolExecutor
    whose workers were started with `init_worker`."""
    if executor is not None:
        # one worker does the one-off grid search; the rest read its cache file
        executor.submit(_warm_remote, room_counts, num_floors).result()
        futures = [executor.submit(_one_remote, room_counts, num_floors, seed + i) for i in range(n_candidates)]
        results = [f.result() for f in futures]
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
                  requirements: Optional[Requirements] = None) -> List[Candidate]:
    """The `top_k` best of `n_candidates` generated buildings."""
    return generate_candidates(tileset, room_counts, num_floors, n_candidates, seed, workers, requirements)[:top_k]
