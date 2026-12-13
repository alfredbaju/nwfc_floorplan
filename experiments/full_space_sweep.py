"""Sweep the whole supported request space (and a sample outside it) and measure time and rule compliance.

    python experiments/full_space_sweep.py first      # every supported request x 3 seeds, one attempt each
    python experiments/full_space_sweep.py app        # every supported request through the app's generation path
    python experiments/full_space_sweep.py extended   # a sample of requests the app allows but the grid cache lacks
    python experiments/full_space_sweep.py recheck    # run the requests that failed `app` once more (new random seeds)
    python experiments/full_space_sweep.py second     # a second pass of `app` over the requests still supported
    python experiments/full_space_sweep.py refuse     # add the requests that failed both runs to data/unsupported_requests.json
    python experiments/full_space_sweep.py summary    # write results/FULL_SPACE.md from the CSVs

first     (library, one attempt per seed, no retry): is a building built from a random seed valid? and how long does one
          attempt take? 8 requests run at a time on separate processes, so each time includes some CPU sharing.
app       (timed_generation.generate, exactly what a click does, with the app's 50 s engine budget): does every request
          return a rule-passing new layout within the limit?  One at a time, nothing else running.
extended  the same as `app` for a seeded sample of the requests the UI accepts but the prebuilt cache does not cover
          (no bedroom, no bathroom, no kitchen, several living rooms): there the guarantee is the time limit only.

Resumable: rows already in the CSV are skipped. Run it on an otherwise idle machine.
"""
from __future__ import annotations

import csv
import multiprocessing as mp
import os
import random
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), HERE]
os.chdir(ROOT)

RESULTS = os.path.join(ROOT, "results")
FIRST_CSV = os.path.join(RESULTS, "full_space_first_attempt.csv")
APP_CSV = os.path.join(RESULTS, "full_space_app.csv")
EXT_CSV = os.path.join(RESULTS, "extended_space_app.csv")
RECHECK_CSV = os.path.join(RESULTS, "full_space_recheck.csv")
SECOND_CSV = os.path.join(RESULTS, "full_space_app_second_pass.csv")
SEEDS_PER_REQUEST = 3
APP_BUDGET = 50.0          # the app's engine budget (its limit is 60 s; drawing the page needs the rest)
EXTENDED_SAMPLE = 80

FIELDS_FIRST = ["floors", "bed", "bath", "kit", "balc", "seed", "hard", "quality", "corridor", "seconds", "error"]
FIELDS_APP = ["floors", "bed", "bath", "kit", "liv", "balc", "seconds", "got", "hard", "degraded", "timed_out", "tried",
              "repeats", "invalid", "novelty", "error"]


def supported_requests():
    from multi_floor import unsupported_reason
    from prebuild_grids import requests
    return [r for r in requests() if not unsupported_reason(*r)]


def extended_requests(n=EXTENDED_SAMPLE, seed=1):
    """A seeded sample of requests the UI allows (refusal_reason is None) that are outside the prebuilt cache."""
    from suggest import refusal_reason
    cached = {(f, tuple(sorted(c.items()))) for f, c in supported_requests()}
    rng = random.Random(seed)
    pool = []
    for floors in (1, 2, 3):
        for bed in range(0, 9):
            for bath in range(0, 9):
                for kit in range(0, 3):
                    for liv in ((1,) if floors > 1 else range(0, 5)):
                        for balc in ((0,) if floors == 1 else range(0, 4)):
                            counts = {"BED": bed, "BATH": bath, "KIT": kit, "LIV": liv}
                            if balc:
                                counts["BALC"] = balc
                            counts = {k: v for k, v in counts.items() if v}
                            if not counts or refusal_reason(floors, counts):
                                continue
                            if (floors, tuple(sorted(counts.items()))) in cached:
                                continue
                            pool.append((floors, counts))
    # the four kinds of "outside" get a fair share: no bedroom, no bathroom, no kitchen, other living-room counts
    kinds = {
        "no bedroom": [r for r in pool if not r[1].get("BED")],
        "no bathroom": [r for r in pool if r[1].get("BED") and not r[1].get("BATH")],
        "no kitchen": [r for r in pool if r[1].get("BED") and r[1].get("BATH") and not r[1].get("KIT")],
        "living rooms": [r for r in pool if r[1].get("BED") and r[1].get("BATH") and r[1].get("KIT") and r[1].get("LIV", 1) != 1],
    }
    out = []
    for name, items in kinds.items():
        take = min(len(items), n // 4)
        out += rng.sample(items, take)
    rng.shuffle(out)
    return out


# ---------------------------------------------------------------------------------------------------------------
# first attempt, 8 at a time

_TS = _SC = None


def _init():
    global _TS, _SC
    from heuristic_model import ContextScorer
    from tileset import Tileset
    _TS = Tileset.load(os.path.join(ROOT, "data", "tileset_core.json"))
    sc = os.path.join(ROOT, "data", "context_scorer.npz")
    _SC = ContextScorer.load(sc) if os.path.exists(sc) else None


def _one(args):
    floors, counts, seed = args
    from timed_generation import Job, run_job
    t0 = time.perf_counter()
    try:
        o = run_job(_TS, _SC, Job(floors, dict(counts)), seed)
        return (floors, counts, seed, o.hard, round(o.rules["quality"], 1), round(o.corridor, 4), round(o.seconds, 2), "")
    except Exception as exc:   # noqa: BLE001
        return (floors, counts, seed, -1, 0, 0, round(time.perf_counter() - t0, 2), f"{type(exc).__name__}: {str(exc)[:80]}")


def _append(path, fields, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(fields)
        w.writerow(row)


def _done(path, keyfn):
    if not os.path.exists(path):
        return set()
    with open(path, newline="") as fh:
        return {keyfn(r) for r in csv.DictReader(fh)}


def run_first():
    reqs = supported_requests()
    done = _done(FIRST_CSV, lambda r: (int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["balc"]), int(r["seed"])))
    tasks = []
    for i, (floors, counts) in enumerate(reqs):
        for k in range(SEEDS_PER_REQUEST):
            seed = 700_000 + 1000 * i + k
            key = (floors, counts["BED"], counts["BATH"], counts["KIT"], counts.get("BALC", 0), seed)
            if key not in done:
                tasks.append((floors, counts, seed))
    print(f"first attempt: {len(tasks)} buildings to do ({len(reqs)} requests x {SEEDS_PER_REQUEST} seeds)", flush=True)
    ctx = mp.get_context("spawn")
    t0, n = time.time(), 0
    with ctx.Pool(8, initializer=_init) as pool:
        for floors, counts, seed, hard, q, cor, sec, err in pool.imap_unordered(_one, tasks, chunksize=1):
            _append(FIRST_CSV, FIELDS_FIRST, [floors, counts["BED"], counts["BATH"], counts["KIT"], counts.get("BALC", 0), seed, hard, q, cor, sec, err])
            n += 1
            if n % 50 == 0:
                print(f"  {n}/{len(tasks)}  {time.time() - t0:.0f}s", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# the app's path, one request at a time

def failed_in_app_run():
    """Keys (floors, bed, bath, kit, liv, balc) of requests whose app-path run showed nothing, broke a rule, or was degraded."""
    return {(int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["liv"]), int(r["balc"]))
            for r in _rows(APP_CSV) if int(r["got"]) == 0 or int(r["hard"]) != 0 or int(r["degraded"])}


def run_app(extended=False, recheck=False, second=False):
    from timed_generation import Job, LayoutStore, WorkerPool, generate
    reqs = extended_requests() if extended else supported_requests()
    path = EXT_CSV if extended else APP_CSV
    if recheck:   # a second, independent run (new random seeds) of only the requests that failed the first time
        bad = failed_in_app_run()
        reqs = [r for r in reqs if (r[0], r[1].get("BED", 0), r[1].get("BATH", 0), r[1].get("KIT", 0), r[1].get("LIV", 0), r[1].get("BALC", 0)) in bad]
        path = RECHECK_CSV
    if second:    # a second full pass (other random seeds) over the requests that are still supported
        from multi_floor import unsupported_reason
        reqs = [r for r in reqs if not unsupported_reason(*r)]
        path = SECOND_CSV
    done = _done(path, lambda r: (int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["liv"]), int(r["balc"])))
    store = LayoutStore(os.path.join(tempfile.mkdtemp(prefix="nwfc_sweep_"), "history.jsonl"))
    pool = WorkerPool(size=8)
    rng = random.Random(8 if second else 7)
    print(f"{'extended' if extended else 'supported'} space through the app's path: {len(reqs)} requests, {len(reqs) - len(done)} to do", flush=True)
    time.sleep(3)   # let the workers finish warming up
    try:
        for i, (floors, counts) in enumerate(reqs):
            key = (floors, counts.get("BED", 0), counts.get("BATH", 0), counts.get("KIT", 0), counts.get("LIV", 0), counts.get("BALC", 0))
            if key in done:
                continue
            job = Job(floors, dict(counts))
            t0 = time.monotonic()
            err = ""
            try:
                b = generate(pool, job, want=1, budget=APP_BUDGET, store=store, rng=rng)
            except Exception as exc:   # noqa: BLE001
                b, err = None, f"{type(exc).__name__}: {str(exc)[:80]}"
            sec = time.monotonic() - t0
            got = len(b.outcomes) if b else 0
            hard = b.outcomes[0].hard if got else -1
            _append(path, FIELDS_APP, [floors, key[1], key[2], key[3], key[4], key[5], round(sec, 2), got, hard,
                                       int(bool(b and b.degraded)), int(bool(b and b.timed_out)), b.tried if b else 0,
                                       b.repeats if b else 0, b.invalid if b else 0,
                                       round(b.outcomes[0].novelty, 3) if got else "", err])
            if (i + 1) % 25 == 0:
                print(f"  {i + 1}/{len(reqs)}  last {sec:.1f}s", flush=True)
    finally:
        pool.close()


# Refused on extra evidence: passed the recheck but not reliably. Eight further clicks (13 Dec 2026, 50 s budget) gave a
# rule-passing layout in 6 and hit the deadline in 2 (12.1 to 32.6 s when it worked).
EXTRA_REFUSED = {(2, 4, 6, 1, 2): "first run: deadline; recheck: ok in 40 s; 8 more clicks: 6 ok, 2 deadline"}


def refuse():
    """Add to data/unsupported_requests.json every request that failed the app run AND the recheck (reproducible failures)."""
    import json
    first = failed_in_app_run()
    again = {(int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["liv"]), int(r["balc"]))
             for r in _rows(RECHECK_CSV) if int(r["got"]) == 0 or int(r["hard"]) != 0 or int(r["degraded"])}
    path = os.path.join(ROOT, "data", "unsupported_requests.json")
    current = {tuple(r) for r in json.load(open(path))}
    add = {(f, b, ba, k, bal) for (f, b, ba, k, liv, bal) in first & again} | set(EXTRA_REFUSED)
    merged = sorted(current | add)
    json.dump([list(r) for r in merged], open(path, "w"))
    print(f"refused before: {len(current)}; added: {len(add - current)}; now: {len(merged)}")


# ---------------------------------------------------------------------------------------------------------------
# summary

def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def _pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))] if xs else float("nan")


def summary():
    import statistics as st
    out = ["# Whole-space sweep (generated by `experiments/full_space_sweep.py summary`)", ""]
    first = _rows(FIRST_CSV)
    if first:
        out += ["## 1. First attempt, every supported request, 3 seeds each (library, no retry)", "",
                "| floors | buildings | pass every hard rule | mean s | p95 s | max s | mean quality |", "|---|---|---|---|---|---|---|"]
        for fl in (1, 2, 3, "all"):
            rs = [r for r in first if fl == "all" or int(r["floors"]) == fl]
            if not rs:
                continue
            ok = sum(int(r["hard"]) == 0 for r in rs)
            secs = [float(r["seconds"]) for r in rs]
            q = [float(r["quality"]) for r in rs if int(r["hard"]) >= 0]
            out.append(f"| {fl} | {len(rs)} | {ok} ({100 * ok / len(rs):.1f}%) | {st.mean(secs):.1f} | {_pct(secs, .95):.1f} | {max(secs):.1f} | {st.mean(q):.1f} |")
        fails = [r for r in first if int(r["hard"]) != 0]
        by_req = {}
        for r in fails:
            by_req.setdefault((r["floors"], r["bed"], r["bath"], r["kit"], r["balc"]), 0)
            by_req[(r["floors"], r["bed"], r["bath"], r["kit"], r["balc"])] += 1
        out += ["", f"Buildings that broke a hard rule or failed: {len(fails)} (across {len(by_req)} requests; "
                    f"failed outright: {sum(int(r['hard']) < 0 for r in first)}).", ""]
        if by_req:
            out += ["Requests with a failing seed (floors, bed, bath, kit, balc: failing seeds of 3):", ""]
            out += [f"* {k}: {v}" for k, v in sorted(by_req.items(), key=lambda kv: -kv[1])[:40]]
            out.append("")
    for title, path in (("2. The app's path, every supported request (one click each, 50 s engine budget)", APP_CSV),
                        ("3. The app's path, sample of requests outside the prebuilt cache", EXT_CSV)):
        rows = _rows(path)
        if not rows:
            continue
        secs = [float(r["seconds"]) for r in rows]
        got = [r for r in rows if int(r["got"]) > 0]
        clean = [r for r in got if int(r["hard"]) == 0 and not int(r["degraded"])]
        out += [f"## {title}", "",
                f"* requests: {len(rows)}; a layout shown: {len(got)}; passing every hard rule: {len(clean)} ({100 * len(clean) / len(rows):.1f}%)",
                f"* degraded (shown, but breaks a rule): {sum(int(r['degraded']) for r in rows)}; hit the deadline: {sum(int(r['timed_out']) for r in rows)}; "
                f"nothing shown: {len(rows) - len(got)}; errors: {sum(bool(r['error']) for r in rows)}",
                f"* seconds (engine, click to result): mean {st.mean(secs):.1f}, median {_pct(secs, .5):.1f}, p95 {_pct(secs, .95):.1f}, max {max(secs):.1f}",
                f"* requests over 50 s: {sum(s > 50 for s in secs)}", ""]
        slow = sorted(rows, key=lambda r: -float(r["seconds"]))[:8]
        out += ["Slowest:", ""] + [f"* {r['floors']} floors, bed {r['bed']}, bath {r['bath']}, kit {r['kit']}, liv {r['liv']}, balc {r['balc']}: "
                                    f"{r['seconds']} s (got {r['got']}, hard {r['hard']}, degraded {r['degraded']})" for r in slow] + [""]
    # after the refusals: the requests that are still supported
    import json
    refused = {tuple(r) for r in json.load(open(os.path.join(ROOT, "data", "unsupported_requests.json")))}
    app_rows = _rows(APP_CSV)
    first_rows = _rows(FIRST_CSV)

    def kept(r):
        return (int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["balc"])) not in refused
    keep = [r for r in app_rows if kept(r)]
    if keep:
        secs = [float(r["seconds"]) for r in keep]
        clean = [r for r in keep if int(r["got"]) > 0 and int(r["hard"]) == 0 and not int(r["degraded"])]
        fk = [r for r in first_rows if kept(r)]
        again = {(int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["balc"])): r for r in _rows(RECHECK_CSV)}
        miss = [r for r in keep if r not in clean]
        out += ["## 4. After the refusals: the requests that are still supported", "",
                f"The {len(app_rows) - len(keep)} requests that failed the app run were added to `data/unsupported_requests.json` "
                f"(`full_space_sweep.py refuse`): all but one failed the recheck as well; the other (2 floors, bed 4, bath 6, kit 1, balc 2) passed the recheck "
                f"but not reliably (8 further clicks: 6 rule-passing layouts, 2 deadlines). {len(keep)} requests remain supported.", "",
                f"* app path, first run: {len(clean)} of {len(keep)} requests returned a layout passing every hard rule within the budget; "
                f"seconds mean {st.mean(secs):.1f}, median {_pct(secs, .5):.1f}, p95 {_pct(secs, .95):.1f}, max {max(secs):.1f}",
                ("* first-attempt library run (3 seeds each, no retry): "
                 f"{sum(int(r['hard']) == 0 for r in fk)} of {len(fk)} buildings ({100 * sum(int(r['hard']) == 0 for r in fk) / len(fk):.1f}%) pass every hard rule") if fk else ""]
        for r in miss:
            k = (int(r["floors"]), int(r["bed"]), int(r["bath"]), int(r["kit"]), int(r["balc"]))
            rr = again.get(k)
            out.append(f"* did not pass on the first run: {r['floors']} floors, bed {r['bed']}, bath {r['bath']}, kit {r['kit']}, balc {r['balc']} "
                       f"(got {r['got']}, {r['seconds']} s); second run: " + (f"got {rr['got']}, hard {rr['hard']}, {rr['seconds']} s" if rr else "not rerun"))
        sec = _rows(SECOND_CSV)
        if sec:
            s2 = [float(r["seconds"]) for r in sec]
            ok2 = [r for r in sec if int(r["got"]) > 0 and int(r["hard"]) == 0 and not int(r["degraded"])]
            out.append(f"* app path, second full pass (other random seeds): {len(ok2)} of {len(sec)} requests returned a layout passing every hard rule; "
                       f"seconds mean {st.mean(s2):.1f}, median {_pct(s2, .5):.1f}, p95 {_pct(s2, .95):.1f}, max {max(s2):.1f}; "
                       f"requests over 50 s: {sum(x > 50 for x in s2)}")
        out.append("")
    path = os.path.join(RESULTS, "FULL_SPACE.md")
    open(path, "w").write("\n".join(out))
    print("\n".join(out))
    print(f"\nwritten {path}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "summary"
    os.makedirs(RESULTS, exist_ok=True)
    if mode == "first":
        run_first()
    elif mode == "app":
        run_app()
    elif mode == "extended":
        run_app(extended=True)
    elif mode == "recheck":
        run_app(recheck=True)
    elif mode == "second":
        run_app(second=True)
    elif mode == "refuse":
        refuse()
    else:
        summary()
