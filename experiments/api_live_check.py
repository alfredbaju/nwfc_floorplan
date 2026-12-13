"""Live check of the REST API (a real uvicorn server, real HTTP).

    uvicorn api:app --app-dir src --port 8000          # in another terminal
    python experiments/api_live_check.py http://localhost:8000

Exits 0 only if every check passes. Uses only the standard library.
"""
import concurrent.futures as cf
import json
import sys
import time
import urllib.error
import urllib.request

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
LIMIT = 55.0
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def call(path, body=None, timeout=120):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read()), time.time() - t
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), time.time() - t


def body(bed, bath, floors=1, kit=1, balc=0, seed=1, **kw):
    return {"rooms": {"bedroom": bed, "bathroom": bath, "kitchen": kit, "balcony": balc}, "floors": floors, "seed": seed, **kw}


st, js, dt = call("/health")
check("GET /health", st == 200 and js["status"] == "ok", str(js))

st, js, dt = call("/generate", body(2, 1, candidates=4, top=2))
ok = st == 200 and js["status"] == "success" and len(js["results"]) >= 1 and "schematic" in js["notice"].lower()
check("POST /generate small request: success, a result, schematic notice", ok, f"{dt:.1f} s")
if ok:
    r = js["results"][0]
    check("result is valid and carries a grid of floors", r["valid"] and len(r["floors"]) == 1, str(list(r)[:8]))

st, a, _ = call("/generate", body(2, 1, seed=77, candidates=2, avoid_repeats=False))
st2, b, _ = call("/generate", body(2, 1, seed=77, candidates=2, avoid_repeats=False))
check("same seed gives the same building", st == st2 == 200 and a["results"][0]["floors"] == b["results"][0]["floors"])

s1, a1, _ = call("/generate", body(3, 2, seed=5, candidates=2))
s2, a2, _ = call("/generate", body(3, 2, seed=5, candidates=2))
check("repeating a request returns a different layout (avoid_repeats)",
      s1 == s2 == 200 and a1["results"][0]["floors"] != a2["results"][0]["floors"], f"already returned {a2['layouts_already_returned']}")

st, js, dt = call("/generate", body(3, 3, floors=2, balc=1, candidates=3, render=True))
check("2 floors with balcony and PNGs", st == 200 and len(js["results"][0]["images"]) == 2, f"{dt:.1f} s")

st, js, dt = call("/generate", body(6, 6, floors=3, candidates=4))
check("heavy: 3 floors, 6 bed, 6 bath answered within the limit", st in (200, 503) and dt < LIMIT + 5, f"HTTP {st} in {dt:.1f} s")

# refusals and bad input
st, js, _ = call("/generate", body(2, 1, floors=1, balc=1))
check("balcony on one floor -> 422", st == 422, str(js.get("detail"))[:80])
st, js, _ = call("/generate", body(1, 3))
check("more than two bathrooms per bedroom -> 422", st == 422)
st, js, _ = call("/generate", body(9, 1))
check("9 bedrooms (out of range) -> 422", st == 422)
st, js, _ = call("/generate", body(2, 1, candidates=2, top=3))
check("top > candidates -> 422", st == 422)
st, js, _ = call("/generate", {"rooms": {}})
check("malformed body -> 422", st == 422)
st, js, _ = call("/generate", body(1, 1, floors=3, kit=2))
check("a refused mix (3 floors, 1 bed, 2 kitchens) -> 422 with a reason", st == 422 and isinstance(js.get("detail"), str), str(js.get("detail"))[:90])

# concurrency
with cf.ThreadPoolExecutor(4) as ex:
    futs = [ex.submit(call, "/generate", body(3, 2, floors=2, seed=100 + i, candidates=3)) for i in range(4)]
    outs = [f.result() for f in futs]
worst = max(o[2] for o in outs)
check("four simultaneous 2-floor requests all answered within the limit", all(o[0] in (200, 503) for o in outs) and worst < LIMIT + 5,
      f"{[round(o[2], 1) for o in outs]} {[o[0] for o in outs]}")

# overload: five heavy requests for a mix that is not in the grid cache (no kitchen), more than the workers can serve
with cf.ThreadPoolExecutor(6) as ex:
    futs = [ex.submit(call, "/generate", body(8, 6, floors=3, kit=0, seed=900 + i, candidates=4)) for i in range(5)]
    time.sleep(2)
    late = ex.submit(call, "/generate", body(2, 1, candidates=2))
    outs = [f.result() for f in futs]
    lt = late.result()
check("overload: five slow uncached requests plus one ordinary one are all answered within the limit",
      all(o[0] in (200, 503) for o in outs) and lt[0] in (200, 503) and max(o[2] for o in outs + [lt]) < LIMIT + 5,
      f"slow {[(o[0], round(o[2])) for o in outs]}, ordinary {(lt[0], round(lt[2]))}")
st, js, dt = call("/generate", body(2, 1, candidates=2))
check("after the overload the server serves an ordinary request quickly (workers were freed, not left running)",
      st == 200 and dt < 15, f"{dt:.1f} s")

st, js, dt = call("/health")
check("server still healthy at the end", st == 200 and dt < 5)
bad = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(bad)} of {len(results)} checks passed" + (f"; FAILED: {bad}" if bad else ""))
sys.exit(1 if bad else 0)
