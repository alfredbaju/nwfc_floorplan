"""REST API for the floor-plan generator.

    pip install -r requirements-api.txt
    uvicorn api:app --app-dir src --port 8000

    curl -X POST localhost:8000/generate -H 'content-type: application/json' \\
      -d '{"rooms": {"bedroom": 3, "bathroom": 2}, "floors": 1, "candidates": 4}'

POST /generate generates `candidates` buildings in parallel (seeds seed ..
seed+candidates-1), re-checks each against every layout rule with the
independent checker, and returns the best `top` ranked valid-first. Every
result carries its seed, so it can be regenerated exactly.

Returned layouts are distinct: each differs from the others by at least
`min_distance` of the plan (default 0.10, mirror images count as the same),
and, unless `avoid_repeats` is false, from every layout the server already
returned for the same rooms and floors, so repeating a request gives new ones.
A small request has only so many visibly different layouts; when none is `min_distance` away from those already
returned, the most different layout that is not identical to one is returned (its `distance_to_nearest_other` says
how different), and when every layout generated is identical to one already returned the answer is 409, never a
repeat.

Every request is answered within `NWFC_API_TIME_LIMIT_SECONDS` (default 55): candidates that have not finished by
then are dropped (a candidate still running is stopped by killing its worker process, which is replaced, so a slow
request cannot keep the workers busy afterwards), and if none finished the answer is 503.

Generation runs in a pool of worker processes started at application start-up
(a threaded server cannot fork), each holding the tileset. The first request
for a new combination of rooms also pays a one-off grid search of up to
about 15 seconds; it is cached on disk afterwards.
"""

from __future__ import annotations

import base64
import io
import os
import time
from contextlib import asynccontextmanager
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

import diversity
import service
from killable_pool import KillableExecutor
from visualize import SCHEMATIC_NOTICE
from multi_floor import unsupported_reason
from tileset import Tileset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILESET_PATH = os.environ.get("NWFC_TILESET", os.path.join(ROOT, "data", "tileset_core.json"))
VERSION = "0.1.0"
TIME_LIMIT_SECONDS = float(os.environ.get("NWFC_API_TIME_LIMIT_SECONDS", 55.0))   # a request is answered within this


class Rooms(BaseModel):
    bedroom: int = Field(..., ge=1, le=8)
    bathroom: int = Field(..., ge=1, le=8)
    kitchen: int = Field(1, ge=1, le=2)
    balcony: int = Field(0, ge=0, le=3, description="Balconies go on upper floors only; needs floors >= 2.")


class GenerateRequest(BaseModel):
    rooms: Rooms
    floors: int = Field(1, ge=1, le=3)
    seed: int = Field(0, ge=0, le=2**31 - 1)
    candidates: int = Field(4, ge=1, le=16, description="How many buildings to generate before ranking.")
    top: int = Field(1, ge=1, le=16, description="How many of the best to return.")
    render: bool = Field(False, description="Include a PNG (base64) of every floor.")
    min_distance: float = Field(
        diversity.DEFAULT_MIN_DISTANCE, ge=0.0, le=0.5,
        description="Returned layouts differ from each other by at least this share of the plan "
                    "(mirror images count as the same layout). 0 turns the check off.")
    avoid_repeats: bool = Field(
        True, description="Also differ from every layout this server already returned for the same "
                          "rooms and floors, so repeating a request gives new layouts.")


class GenerateResponse(BaseModel):
    status: str
    requested: Dict[str, int]
    candidates_generated: int   # distinct, valid-or-not candidates left after near-duplicates were dropped
    total_time_ms: int
    results: List[dict]
    layouts_already_returned: int = 0
    notice: str = SCHEMATIC_NOTICE


def to_internal(req: GenerateRequest) -> Dict[str, int]:
    """API room names -> the generator's. One living room per floor is implicit."""
    counts = {"BED": req.rooms.bedroom, "BATH": req.rooms.bathroom, "KIT": req.rooms.kitchen, "LIV": 1}
    if req.rooms.balcony:
        counts["BALC"] = req.rooms.balcony
    return {k: v for k, v in counts.items() if v > 0}


def _render_png(tileset, grid, title) -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from visualize import render_floor_plan

    fig = render_floor_plan(grid, tileset, title=title)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=60, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def create_app(workers: Optional[int] = None, tileset_path: str = TILESET_PATH) -> FastAPI:
    n_workers = workers or int(os.environ.get("NWFC_API_WORKERS", max(1, min(4, os.cpu_count() or 1))))

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.tileset = Tileset.load(tileset_path)
        app.state.pool = KillableExecutor(n_workers, initializer=service.init_worker, initargs=(tileset_path,))
        app.state.workers = n_workers
        app.state.history = diversity.LayoutHistory()
        yield
        app.state.pool.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="N-WFC floor-plan generator", version=VERSION, lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": VERSION, "workers": getattr(app.state, "workers", 0)}

    @app.post("/generate", response_model=GenerateResponse)
    def generate(req: GenerateRequest):
        if req.rooms.balcony and req.floors < 2:
            raise HTTPException(422, "balconies are only placed on upper floors: use floors >= 2")
        if req.top > req.candidates:
            raise HTTPException(422, "top cannot exceed candidates")
        if req.rooms.bathroom > 2 * req.rooms.bedroom:
            raise HTTPException(422, "a bathroom must sit against a bedroom: at most 2 bathrooms per bedroom")
        counts = to_internal(req)
        reason = unsupported_reason(req.floors, counts)
        if reason:
            raise HTTPException(422, reason)
        t0 = time.perf_counter()
        history_key = (tuple(sorted(counts.items())), req.floors)
        known = app.state.history.get(history_key) if req.avoid_repeats else []
        stats: dict = {}
        ranked = service.generate_candidates(
            app.state.tileset, counts, num_floors=req.floors, n_candidates=req.candidates,
            seed=req.seed, executor=app.state.pool,
            min_distance=req.min_distance, known=known, want=req.top,
            deadline=time.monotonic() + TIME_LIMIT_SECONDS, relax=bool(known), stats=stats)
        if not ranked and known and stats.get("generated"):
            raise HTTPException(409, "every layout generated for these rooms is identical to one this server has already "
                                     "returned (a small request has few different layouts); change the rooms or floors, "
                                     "or set avoid_repeats to false")
        if not ranked:
            raise HTTPException(503, "no candidate finished within the time limit or generation failed for every "
                                     "candidate; try again, fewer candidates, or different room counts")
        results = []
        for cand in ranked[:req.top]:
            item = cand.to_dict()
            if req.render:
                item["images"] = [_render_png(app.state.tileset, f.grid, f"Floor {f.floor_number}")
                                  for f in cand.floors]
            results.append(item)
            app.state.history.add(history_key, cand.signature)
        return GenerateResponse(
            status="success" if results[0]["valid"] else "best_effort",
            requested=counts, candidates_generated=len(ranked),
            total_time_ms=round(1000 * (time.perf_counter() - t0)), results=results,
            layouts_already_returned=len(known))

    return app


app = create_app()
