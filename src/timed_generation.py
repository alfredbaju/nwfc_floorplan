"""Generation with a hard time limit and layouts that are never repeated.

Why this exists. Generating one building takes 3 to 15 s, but a request can need several attempts (a layout that
breaks a rule, or one already shown), and a request whose grid is not cached needs a grid search of minutes. A
threaded host such as Streamlit also cannot fork, so candidates used to run one after another. Here:

* **Parallel workers.** A pool of worker processes (``WorkerPool``) generates several candidate seeds at once; the
  first candidate that is valid and new is taken and the rest are stopped.
* **A hard deadline.** ``generate`` stops at ``budget`` seconds after the click (default 45 s, leaving the rest of
  the 60 s limit for drawing). Workers still busy at the deadline are killed and replaced, so no request can run
  past it, whatever the solver is doing.
* **A bounded grid search.** A request whose grid is not cached is searched by one worker for at most
  ``GRID_SEARCH_SECONDS``; the best grid found so far is then used (and cached).
* **No repeats.** Every layout that is returned is recorded in a ``LayoutStore`` (kept on disk between runs). A new
  candidate is never identical to a recorded layout of the same request (mirror images count as identical). It is
  taken at once if it also differs from every recorded layout by at least ``diversity.DEFAULT_MIN_DISTANCE`` of the
  plan; if only less different layouts turn up (a small request admits few visibly different ones), the most
  different of them is taken after ``NOVELTY_PATIENCE_SECONDS``. If every attempt is identical to a shown layout,
  nothing is returned rather than a repeat. The one exception is a seed the user typed (or a share code): that is
  an explicit request to reproduce a layout.

No Streamlit here.
"""

from __future__ import annotations

import base64
import json
import multiprocessing as mp
import os
import random
import sys
import threading
import time
import zlib
from dataclasses import dataclass, field
from multiprocessing.connection import wait
from typing import Dict, List, Optional, Sequence

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import diversity  # noqa: E402

HARD_LIMIT_SECONDS = 60.0       # what a user may wait, click to finished page
DEFAULT_BUDGET_SECONDS = 45.0   # generation deadline from the click; the rest is for validating and drawing
GRID_SEARCH_SECONDS = 20.0      # most one worker spends searching a grid that is not cached
STORE_LIMIT = 4000              # layouts remembered per request
MAX_CONSECUTIVE_REPEATS = 24    # this many identical layouts in a row and the request is taken to have run out of new ones
NOVELTY_PATIENCE_SECONDS = 12.0  # after this long, a layout that differs less than min_distance (but is not identical) is taken

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TILESET_PATH = os.path.join(_ROOT, "data", "tileset_core.json")
_MODEL_PATH = os.path.join(_ROOT, "data", "context_scorer.npz")
_ROOM_CODES = {t: i + 1 for i, t in enumerate(("BALC", "BATH", "BED", "COR", "ENT", "EXT", "KIT", "LIV", "STAIR"))}


# ---------------------------------------------------------------------------------------------------------------
# What is generated, and what comes back

@dataclass
class Job:
    """One request: the number of floors, exact room counts and the options that change the layout."""
    floors: int
    counts: Dict[str, int]
    second_entrance: bool = False
    enforce_l2: bool = True
    use_scorer: bool = True
    auto_repair: bool = True

    def key(self) -> str:
        counts = ",".join(f"{k}{v}" for k, v in sorted(self.counts.items()) if v)
        return f"f{self.floors}|{counts}|e{int(self.second_entrance)}"


@dataclass
class Outcome:
    """One generated building, already validated: everything the page shows, as plain data."""
    seed: int
    floors: List[dict]            # per floor: floor_number, grid, is_ground, structural_valid, reachable, ...
    detail: Optional[dict]        # the single-floor pipeline's full result (None for multi-floor buildings)
    rules: dict                   # {"quality": float, "hard": [(constraint, message), ...]}
    hard: int                     # broken hard rules (0 = every rule passes)
    corridor: float
    rank_key: tuple               # best first; see service.report_rank_key
    row: dict                     # the candidate-table row without the "best" column
    soft: tuple                   # (score, max) of the soft quality checks (single floor)
    signature: np.ndarray         # room-type codes, floors x rows x cols
    seconds: float
    novelty: float = 1.0          # distance to the closest layout shown before (1.0 = nothing to compare with)


@dataclass
class Batch:
    outcomes: List[Outcome] = field(default_factory=list)   # best first
    elapsed: float = 0.0
    timed_out: bool = False
    tried: int = 0                 # candidates that finished
    repeats: int = 0               # dropped because the layout was already shown (identical, mirror images included)
    less_novel: int = 0            # kept only as a fallback: new, but closer than min_distance to a layout shown before
    invalid: int = 0               # dropped (or kept as a fallback) because they broke a hard rule
    degraded: bool = False         # no rule-passing new layout in time: these break a hard rule
    exhausted: bool = False        # gave up early: attempt after attempt repeated a layout already shown
    errors: List[str] = field(default_factory=list)


def encode_grids(tileset, grids) -> np.ndarray:
    return np.array([[[_ROOM_CODES.get(tileset.tiles[t].room_type, 0) for t in row] for row in grid]
                     for grid in grids], dtype=np.uint8)


# ---------------------------------------------------------------------------------------------------------------
# Layouts already shown

class LayoutStore:
    """The layouts already returned, per request, kept on disk (one JSON line each) so they are not repeated in
    a later session either. ``path=None`` keeps them in memory only. Thread-safe."""

    def __init__(self, path: Optional[str] = None, limit: int = STORE_LIMIT):
        self.path = path
        self.limit = limit
        self._lock = threading.RLock()
        self._rows: Dict[str, List[tuple]] = {}      # key -> [(seed, array)]
        self._stacks: Dict[tuple, np.ndarray] = {}   # (key, shape) -> stacked arrays
        if path:
            self._load()

    @staticmethod
    def default_path() -> str:
        base = os.environ.get("NWFC_HISTORY_FILE")
        if base:
            return base
        return os.path.join(os.path.expanduser("~"), ".cache", "nwfc-floorplan", "layout_history.jsonl")

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                for line in fh:
                    try:
                        rec = json.loads(line)
                        raw = zlib.decompress(base64.b64decode(rec["z"]))
                        arr = np.frombuffer(raw, dtype=np.uint8).reshape(rec["shape"])
                        self._rows.setdefault(rec["k"], []).append((int(rec["seed"]), arr))
                    except (ValueError, KeyError, zlib.error):
                        continue   # a damaged line is skipped, the rest still count
        except OSError:
            pass

    def count(self, key: str) -> int:
        with self._lock:
            return len(self._rows.get(key, ()))

    def seeds(self, key: str) -> set:
        with self._lock:
            return {s for s, _ in self._rows.get(key, ())}

    def arrays(self, key: str) -> List[np.ndarray]:
        with self._lock:
            return [a for _, a in self._rows.get(key, ())]

    def add(self, key: str, seed: int, arr: np.ndarray) -> None:
        with self._lock:
            rows = self._rows.setdefault(key, [])
            rows.append((int(seed), arr))
            if len(rows) > self.limit:
                del rows[0]
            self._stacks = {k: v for k, v in self._stacks.items() if k[0] != key}
            if self.path:
                try:
                    os.makedirs(os.path.dirname(self.path), exist_ok=True)
                    rec = {"k": key, "seed": int(seed), "shape": list(arr.shape),
                           "z": base64.b64encode(zlib.compress(arr.tobytes(), 6)).decode("ascii")}
                    with open(self.path, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
                except OSError:
                    pass   # the record is a convenience across sessions; the in-memory copy still works

    def distance(self, key: str, arr: np.ndarray, extra: Sequence[np.ndarray] = ()) -> float:
        """Distance (share of differing cells, best of the four mirror images) to the closest recorded layout of
        ``key`` or of ``extra``; 1.0 when there is none."""
        with self._lock:
            stack = self._stacks.get((key, arr.shape))
            if stack is None:
                same = [a for _, a in self._rows.get(key, ()) if a.shape == arr.shape]
                stack = np.stack(same) if same else np.empty((0,) + arr.shape, dtype=np.uint8)
                self._stacks[(key, arr.shape)] = stack
        mine = [a for a in extra if a.shape == arr.shape]
        if mine:
            stack = np.concatenate([stack, np.stack(mine)]) if len(stack) else np.stack(mine)
        if not len(stack):
            return 1.0
        best = 1.0
        for flip_rows in (False, True):
            for flip_cols in (False, True):
                a = arr[:, ::-1, :] if flip_rows else arr
                a = a[:, :, ::-1] if flip_cols else a
                best = min(best, float((stack != a).mean(axis=(1, 2, 3)).min()))
        return best


# ---------------------------------------------------------------------------------------------------------------
# Generating and checking one candidate (this runs inside a worker process)

def draw_random_request(rng):
    """A random supported request (floors, room counts) for Random mode."""
    from multi_floor import unsupported_reason
    while True:
        floors = rng.choice((1, 1, 2, 3))
        bed = rng.randint(2 * floors - 1, 6)   # enough bedrooms that no floor is nearly empty
        counts = {"BED": bed, "BATH": rng.randint(1, min(2 * bed, 5)), "KIT": 1, "LIV": 1}
        if floors > 1:
            balc = rng.randint(0, 2)
            if balc:
                counts["BALC"] = balc
        try:
            if not unsupported_reason(floors, counts):
                return floors, counts
        except ValueError:
            pass


def rules_summary(plans, room_counts, building):
    """The independent validator (the one the benchmarks use) on a finished plan: the broken hard rules and the
    quality score, as plain data."""
    from constraints import Requirements, validate_building, validate_floorplan
    if building:
        report = validate_building(plans, room_counts)
        hard = [v for f in report.floors for v in f.hard_violations] + \
               [v for v in report.building_violations if v.severity.value == "hard"]
    else:
        report = validate_floorplan(plans[0], Requirements(room_counts=room_counts) if room_counts else None)
        hard = report.hard_violations
    return {"quality": report.quality_score, "hard": [(v.constraint, v.message) for v in hard]}


def floor_summary(floor) -> dict:
    """The few values of one generated floor (multi_floor.FloorResult) that the page shows."""
    return {"floor_number": floor.floor_number, "grid": floor.grid, "is_ground": floor.is_ground_floor,
            "structural_valid": floor.structural_valid, "reachable": floor.reachable,
            "unreachable": len(floor.unreachable_cells), "room_counts": dict(floor.room_counts_actual),
            "stair_positions": floor.stair_positions}


def run_job(tileset, scorer, job: Job, seed: int, grid_seconds: float = GRID_SEARCH_SECONDS) -> Outcome:
    """Generate and validate one building for ``seed``. Raises on failure."""
    from constraints import validate_building
    from floorplan import FloorPlan
    from multi_floor import generate_multi_floor_building, plan_shared_grid
    from service import report_rank_key
    from single_floor import generate_single_floor, score_quality
    t0 = time.perf_counter()
    counts = dict(job.counts)
    detail, soft = None, (0, 0)
    if job.floors > 1:
        floors = generate_multi_floor_building(
            tileset, num_floors=job.floors, room_counts=counts, C=4, enforce_layer2=job.enforce_l2,
            context_scorer=scorer if job.use_scorer else None, seed=seed,
            second_entrance_near_kitchen=job.second_entrance)
        infos = [floor_summary(f) for f in floors]
    else:
        A, B = plan_shared_grid(tileset, 1, counts, time_budget=grid_seconds)   # the same grid search every path uses
        detail = generate_single_floor(seed, True, counts, A, B, 4, job.enforce_l2, scorer, job.use_scorer,
                                       job.second_entrance, job.auto_repair, tileset)
        if detail is None:
            raise RuntimeError("generation failed for this seed")
        rep = detail["report"]
        infos = [{"floor_number": 1, "grid": detail["grid"], "is_ground": True,
                  "structural_valid": rep.structural_valid, "reachable": rep.functional_solvable,
                  "unreachable": len(rep.unreachable_cells), "room_counts": detail["actual_counts"],
                  "stair_positions": None}]
        soft = score_quality(detail, job.second_entrance, False, tileset)
    plans = [FloorPlan.from_grid(f["grid"], tileset, f["floor_number"]) for f in infos]
    report = validate_building(plans, counts)
    corridor = max(p.share_of("COR", "ENT") for p in plans)
    hard = sum(len(f.hard_violations) for f in report.floors) + len(report.building_violations)
    return Outcome(
        seed=seed, floors=infos, detail=detail, rules=rules_summary(plans, counts, building=job.floors > 1),
        hard=hard, corridor=corridor, rank_key=report_rank_key(report, corridor),
        row={"seed": seed, "all hard rules pass": report.valid, "broken hard rules": hard,
             "quality /100": round(report.quality_score, 1), "corridor share": f"{corridor:.0%}"},
        soft=soft, signature=encode_grids(tileset, [f["grid"] for f in infos]),
        seconds=time.perf_counter() - t0)


def _worker_main(conn, paths, sys_path):
    """Worker process: wait for tasks, run them, send the result back. Loads the tile set and scorer once."""
    sys.path[:0] = [p for p in sys_path if p not in sys.path]
    tileset = scorer = None
    try:   # warm up while idle, so the first task does not pay for imports and loading
        from heuristic_model import ContextScorer
        from tileset import Tileset
        import constraints, multi_floor, service, single_floor  # noqa: F401
        tileset = Tileset.load(paths[0])
        scorer = ContextScorer.load(paths[1]) if os.path.exists(paths[1]) else None
    except Exception:
        tileset = scorer = None   # the first task tries again and reports the error
    while True:
        try:
            msg = conn.recv()
        except (EOFError, OSError):
            return
        if msg is None:
            return
        try:
            if tileset is None:
                from heuristic_model import ContextScorer
                from tileset import Tileset
                tileset = Tileset.load(paths[0])
                scorer = ContextScorer.load(paths[1]) if os.path.exists(paths[1]) else None
            kind = msg[0]
            if kind == "warm":
                from multi_floor import plan_shared_grid
                _, job, grid_seconds = msg
                plan_shared_grid(tileset, job.floors, dict(job.counts), time_budget=grid_seconds)
                conn.send(("warm", None))
            else:
                _, job, seed, grid_seconds = msg
                conn.send(("ok", run_job(tileset, scorer, job, seed, grid_seconds)))
        except Exception as exc:   # a failed seed is reported, the worker lives on
            conn.send(("err", f"{type(exc).__name__}: {str(exc)[:200]}"))


# ---------------------------------------------------------------------------------------------------------------
# The worker pool

class _Worker:
    def __init__(self, ctx, paths):
        self.conn, child = ctx.Pipe()
        self.process = ctx.Process(target=_worker_main, args=(child, paths, list(sys.path)), daemon=True)
        self.process.start()
        child.close()

    def send(self, msg):
        self.conn.send(msg)

    def alive(self) -> bool:
        return self.process.is_alive()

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


class WorkerPool:
    """A fixed set of long-lived worker processes (spawned, so a threaded host can use them). ``lease`` hands the
    idle workers to one generation; workers still busy when it ends are killed and replaced."""

    def __init__(self, size: Optional[int] = None, tileset_path: str = _TILESET_PATH, model_path: str = _MODEL_PATH):
        cpus = os.cpu_count() or 2
        self.size = size or max(2, min(8, cpus // 2))
        self._paths = (tileset_path, model_path)
        self._ctx = mp.get_context("spawn")
        self._cond = threading.Condition()
        self._idle: List[_Worker] = []
        self._closed = False
        os.environ.setdefault("OMP_NUM_THREADS", "1")   # one BLAS thread per worker
        for _ in range(self.size):
            self._idle.append(_Worker(self._ctx, self._paths))

    def lease(self, deadline: float, wanted: Optional[int] = None) -> List[_Worker]:
        """The idle workers (at most ``wanted``), waiting for at least one until ``deadline`` (time.monotonic)."""
        wanted = wanted or self.size
        with self._cond:
            while not self._idle:
                left = deadline - time.monotonic()
                if left <= 0 or self._closed:
                    return []
                self._cond.wait(min(left, 0.5))
            taken, self._idle = self._idle[:wanted], self._idle[wanted:]
        return [w if w.alive() else self._replace(w) for w in taken]

    def _replace(self, worker: _Worker) -> _Worker:
        worker.kill()
        return _Worker(self._ctx, self._paths)

    def release(self, workers: Sequence[_Worker], busy: Sequence[_Worker] = ()):
        """Return workers; those in ``busy`` are still running a task, so they are killed and replaced."""
        busy_ids = {id(w) for w in busy}
        fresh = [self._replace(w) if id(w) in busy_ids else w for w in workers]
        with self._cond:
            self._idle.extend(fresh)
            self._cond.notify_all()

    def close(self):
        with self._cond:
            self._closed = True
            workers, self._idle = self._idle, []
            self._cond.notify_all()
        for w in workers:
            try:
                w.send(None)
            except (OSError, ValueError):
                pass
            w.kill()


# ---------------------------------------------------------------------------------------------------------------
# One generation, within the deadline

def generate(pool: WorkerPool, job: Job, *, want: int = 1, fixed_seed: Optional[int] = None,
             budget: float = DEFAULT_BUDGET_SECONDS, store: Optional[LayoutStore] = None,
             min_distance: float = diversity.DEFAULT_MIN_DISTANCE, started: Optional[float] = None,
             sort_key=None, rng: Optional[random.Random] = None, keep: Optional[int] = None) -> Batch:
    """``want`` buildings for ``job``, finished by ``budget`` seconds after ``started`` (time.monotonic()).

    With ``fixed_seed`` the seeds are ``fixed_seed, fixed_seed + 1, ...`` and every result is returned as it is (a
    seed the user chose is reproduced, not filtered). Otherwise seeds are drawn at random and a candidate is kept
    only if it passes every hard rule and its layout is new (see the module docstring). If no rule-passing new
    layout turns up in time, new layouts that break a rule are returned with ``degraded`` set; if there is no new
    layout at all, ``outcomes`` is empty (``exhausted`` is set when it gave up early because attempt after attempt
    repeated a shown layout). The best ``keep`` (default ``want``) are returned and recorded in ``store``."""
    t0 = time.monotonic() if started is None else started
    deadline = t0 + budget
    batch = Batch()
    rng = rng or random.Random()
    key = job.key()
    fresh = fixed_seed is None
    tried_seeds = set(store.seeds(key)) if (store and fresh) else set()
    fixed = [] if fresh else [fixed_seed + i for i in range(want)]
    accepted: List[Outcome] = []
    fallback: List[Outcome] = []
    lessnovel: List[tuple] = []   # (distance, outcome): new, valid, but closer than min_distance
    taken_arrays: List[np.ndarray] = []
    durations: List[float] = []
    streak = 0   # repeats in a row

    def next_seed() -> Optional[int]:
        if not fresh:
            return fixed.pop(0) if fixed else None
        for _ in range(1000):
            s = rng.randint(0, 1_000_000)
            if s not in tried_seeds:
                tried_seeds.add(s)
                return s
        return None

    from multi_floor import grid_is_cached
    workers = pool.lease(deadline, wanted=pool.size if fresh else max(1, min(pool.size, want)))
    busy: Dict[object, tuple] = {}   # conn -> (worker, seed or None for a grid warm-up, started)
    try:
        if not workers:
            batch.timed_out = True
            return batch
        if not grid_is_cached(job.floors, job.counts):
            # one worker searches the grid (bounded); the others would repeat the same search
            w = workers[0]
            w.send(("warm", job, min(GRID_SEARCH_SECONDS, max(2.0, deadline - time.monotonic() - 10.0))))
            busy[w.conn] = (w, None, time.monotonic())
            while busy and time.monotonic() < deadline:
                for conn in wait(list(busy), timeout=0.25):
                    try:
                        conn.recv()
                    except (EOFError, OSError):
                        pass
                    busy.pop(conn, None)
        idle = [w for w in workers if w.conn not in busy]
        while len(accepted) < want and not batch.exhausted:
            now = time.monotonic()
            if now >= deadline:
                batch.timed_out = True
                break
            typical = sorted(durations)[len(durations) // 2] if durations else 3.0
            while idle:
                if fresh and now + 0.6 * typical > deadline:
                    if not busy:
                        batch.timed_out = True   # no time left to start even one attempt
                    break   # a new attempt would not finish in time
                seed = next_seed()
                if seed is None:
                    break
                w = idle.pop()
                w.send(("run", job, seed, GRID_SEARCH_SECONDS))
                busy[w.conn] = (w, seed, now)
            if not busy:
                break   # nothing running and nothing left to start
            for conn in wait(list(busy), timeout=max(0.0, min(0.25, deadline - time.monotonic()))):
                w, seed, t_start = busy.pop(conn)
                try:
                    kind, payload = conn.recv()
                except (EOFError, OSError):
                    batch.errors.append("a worker stopped unexpectedly")
                    new = pool._replace(w)
                    workers[workers.index(w)] = new
                    idle.append(new)
                    continue
                idle.append(w)
                if kind != "ok":
                    batch.errors.append(payload)
                    continue
                out: Outcome = payload
                batch.tried += 1
                durations.append(out.seconds)
                if not fresh:
                    accepted.append(out)
                    continue
                d = store.distance(key, out.signature, taken_arrays) if store else diversity_distance(out.signature, taken_arrays)
                if d <= 0.0:
                    batch.repeats += 1
                    streak += 1
                    if streak >= MAX_CONSECUTIVE_REPEATS:
                        batch.exhausted = True
                    continue
                streak = 0
                out.novelty = d
                if out.hard:
                    batch.invalid += 1
                    fallback.append(out)
                    taken_arrays.append(out.signature)
                elif d >= min_distance:
                    accepted.append(out)
                    taken_arrays.append(out.signature)
                else:
                    batch.less_novel += 1
                    lessnovel.append((d, out))
            if (fresh and lessnovel and len(accepted) < want
                    and time.monotonic() - t0 >= min(NOVELTY_PATIENCE_SECONDS, 0.4 * budget)):
                break   # enough waiting for a more different layout; take the most different ones found
    finally:
        still_busy = [b[0] for b in busy.values()]
        pool.release(workers if workers else [], busy=still_busy)
    batch.elapsed = time.monotonic() - t0
    chosen = list(accepted)
    if fresh and len(chosen) < want and lessnovel:
        # the most different of the less novel layouts, each still new compared with what was already taken
        for d, o in sorted(lessnovel, key=lambda t: -t[0]):
            if len(chosen) >= want:
                break
            d_now = store.distance(key, o.signature, [c.signature for c in chosen]) if store else \
                diversity_distance(o.signature, [c.signature for c in chosen])
            if d_now > 0.0:
                o.novelty = d_now
                chosen.append(o)
    if fresh and not chosen and fallback:
        batch.degraded = True
        chosen = fallback
    sort = sort_key or (lambda o: (o.rank_key, o.seed))
    chosen = sorted(chosen, key=sort)[:keep or want]
    if fresh:
        # novelty = distance to what was shown before and to the layouts returned with it, not to candidates that
        # were generated in the same batch and thrown away (they were never shown)
        for i, o in enumerate(chosen):
            earlier = [c.signature for c in chosen[:i]]
            o.novelty = store.distance(key, o.signature, earlier) if store else diversity_distance(o.signature, earlier)
    if store is not None:
        for o in chosen:
            store.add(key, o.seed, o.signature)
    batch.outcomes = chosen
    return batch


def diversity_distance(arr: np.ndarray, others: Sequence[np.ndarray]) -> float:
    """Store-free version of ``LayoutStore.distance`` (candidates compared with each other only)."""
    return LayoutStore(None).distance("", arr, others)
