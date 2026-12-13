"""Latency and throughput of a running REST API (phase2/results/api_latency.csv).

    uvicorn api:app --app-dir src --port 8000 &
    python experiments/api_latency.py http://localhost:8000

Three request classes, each run sequentially (concurrency 1) and the medium one also at concurrency 2 and 4; every request uses a
new seed and asks for 4 candidates. Standard library only.
"""
import csv
import json
import os
import statistics as st
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
OUT = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
CLASSES = {
    "small 1 floor (2 bed, 1 bath)": {"rooms": {"bedroom": 2, "bathroom": 1, "kitchen": 1}, "floors": 1},
    "medium 2 floors (4 bed, 3 bath, 1 balcony)": {"rooms": {"bedroom": 4, "bathroom": 3, "kitchen": 1, "balcony": 1}, "floors": 2},
    "large 3 floors (6 bed, 6 bath, 2 balconies)": {"rooms": {"bedroom": 6, "bathroom": 6, "kitchen": 1, "balcony": 2}, "floors": 3},
}


def post(payload):
    req = urllib.request.Request(URL + "/generate", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = json.loads(r.read())
            return r.status, time.monotonic() - t0, len(body.get("results", []))
    except urllib.error.HTTPError as e:
        return e.code, time.monotonic() - t0, 0


def run(name, base, n, conc, seed0):
    results, lock, nxt = [], threading.Lock(), [0]

    def worker():
        while True:
            with lock:
                i = nxt[0]
                nxt[0] += 1
            if i >= n:
                return
            r = post({**base, "seed": seed0 + i, "candidates": 4, "top": 1})
            with lock:
                results.append(r)
    t0 = time.monotonic()
    ts = [threading.Thread(target=worker) for _ in range(conc)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    wall = time.monotonic() - t0
    lat = sorted(r[1] for r in results)
    ok = sum(r[0] == 200 and r[2] >= 1 for r in results)
    p = lambda q: lat[min(len(lat) - 1, int(round(q * (len(lat) - 1))))]
    return [name, conc, n, ok, round(st.mean(lat), 2), round(p(.5), 2), round(p(.95), 2), round(lat[-1], 2), round(n / wall, 3),
            ";".join(sorted({str(r[0]) for r in results}))]


if __name__ == "__main__":
    rows = []
    seed = 910000
    for name, base in CLASSES.items():
        rows.append(run(name, base, 15, 1, seed)); seed += 1000
        print(rows[-1], flush=True)
    medium = list(CLASSES.items())[1]
    for conc in (2, 4):
        rows.append(run(medium[0], medium[1], 8, conc, seed)); seed += 1000
        print(rows[-1], flush=True)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "api_latency.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["request_class", "concurrency", "requests", "succeeded", "mean_s", "median_s", "p95_s", "max_s", "requests_per_s", "statuses"])
        w.writerows(rows)
