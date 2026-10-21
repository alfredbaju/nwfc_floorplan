"""Run the grid search in a fresh, single-threaded process.

zoning.choose_shared_grid evaluates candidate grids on worker processes, but
forking is only safe from a single-threaded process, and hosts such as
Streamlit or an API server are threaded. In such a host the search calls this
script instead (job as JSON on stdin, the chosen grid printed as JSON); the
result is also written to the grid cache file.

    echo '{"floor_counts": [{"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}], "table": {}}' | python src/grid_search_cli.py
"""

import json
import sys


def main():
    job = json.load(sys.stdin)
    import zoning
    if job.get("cache_file"):
        zoning._GRID_CACHE_FILE = job["cache_file"]
    grid = zoning.choose_shared_grid(job["floor_counts"], compat=zoning._CompatTable(job.get("table") or {}),
                                     time_budget=job.get("time_budget"))
    print(json.dumps(list(grid)))


if __name__ == "__main__":
    main()
