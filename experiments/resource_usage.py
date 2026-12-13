"""Memory and CPU used while generating (phase2/results/resource_usage.csv).

    python experiments/resource_usage.py

Starts the REST API (4 workers) and the app's worker pool (8 workers) itself, reads the resident memory of the whole process tree from
/proc every 0.2 s during a heavy request, and records the peak and the CPU seconds. Linux only. Run on an otherwise idle machine.
"""
import csv
import os
import subprocess
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src"), HERE]
os.chdir(ROOT)
OUT = os.environ.get("NWFC_RESULTS_DIR") or os.path.join(ROOT, "phase2", "results")
TICK = os.sysconf("SC_CLK_TCK")


def tree(pid):
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as fh:
                    parts = fh.read().rsplit(")", 1)[1].split()
                kids.setdefault(int(parts[1]), []).append(int(d))
            except OSError:
                pass
    out, stack = [], [pid]
    while stack:
        p = stack.pop()
        out.append(p)
        stack.extend(kids.get(p, []))
    return out


def rss_mb_and_cpu(pid):
    rss, cpu = 0.0, 0.0
    for p in tree(pid):
        try:
            with open(f"/proc/{p}/status") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        rss += int(line.split()[1]) / 1024
            with open(f"/proc/{p}/stat") as fh:
                f = fh.read().rsplit(")", 1)[1].split()
                cpu += (int(f[11]) + int(f[12])) / TICK
        except OSError:
            pass
    return rss, cpu


def watch(pid, fn):
    peak, stop = [0.0], threading.Event()
    cpu0 = [0.0]

    def loop():
        while not stop.is_set():
            r, _ = rss_mb_and_cpu(pid)
            peak[0] = max(peak[0], r)
            time.sleep(0.2)
    _, c0 = rss_mb_and_cpu(pid)
    t = threading.Thread(target=loop)
    t.start()
    t0 = time.monotonic()
    fn()
    wall = time.monotonic() - t0
    stop.set(); t.join()
    _, c1 = rss_mb_and_cpu(pid)
    return peak[0], c1 - c0, wall


def api_case(rows):
    port = 8123
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "api:app", "--app-dir", "src", "--port", str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://localhost:{port}/health", timeout=2); break
            except Exception:   # noqa: BLE001
                time.sleep(1)
        time.sleep(5)   # workers finish loading the tile set
        idle, _ = rss_mb_and_cpu(proc.pid)
        import json
        body = json.dumps({"rooms": {"bedroom": 6, "bathroom": 6, "kitchen": 1, "balcony": 2}, "floors": 3, "seed": 5, "candidates": 4}).encode()

        def call():
            urllib.request.urlopen(urllib.request.Request(f"http://localhost:{port}/generate", data=body, headers={"Content-Type": "application/json"}), timeout=120).read()
        peak, cpu, wall = watch(proc.pid, call)
        rows.append(["REST API (4 worker processes)", "3 floors, 6 bed, 6 bath, 2 balconies, 4 candidates", 4, round(idle, 1), round(peak, 1), round(cpu, 1), round(wall, 1)])
    finally:
        proc.terminate(); proc.wait(10)


def app_case(rows):
    from timed_generation import Job, LayoutStore, WorkerPool, generate
    import random
    import tempfile
    pool = WorkerPool(size=8)
    try:
        time.sleep(6)
        idle, _ = rss_mb_and_cpu(os.getpid())
        store = LayoutStore(os.path.join(tempfile.mkdtemp(), "h.jsonl"))
        job = Job(3, {"BED": 6, "BATH": 6, "KIT": 1, "LIV": 1, "BALC": 2})
        peak, cpu, wall = watch(os.getpid(), lambda: generate(pool, job, want=1, budget=50.0, store=store, rng=random.Random(3)))
        rows.append(["app worker pool (8 worker processes)", "3 floors, 6 bed, 6 bath, 2 balconies, one click", 8, round(idle, 1), round(peak, 1), round(cpu, 1), round(wall, 1)])
    finally:
        pool.close()


if __name__ == "__main__":
    rows = []
    api_case(rows)
    app_case(rows)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "resource_usage.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["component", "scenario", "workers", "idle_rss_mb", "peak_rss_mb", "cpu_seconds", "wall_seconds"])
        w.writerows(rows)
    for r in rows:
        print(r)
