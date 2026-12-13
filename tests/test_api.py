"""REST API tests (skipped when FastAPI is not installed: requirements-api.txt)."""
import base64

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from api import create_app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(workers=2)) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["workers"] == 2


def test_generate_returns_ranked_valid_layouts(client):
    r = client.post("/generate", json={"rooms": {"bedroom": 3, "bathroom": 2}, "floors": 1,
                                       "candidates": 3, "top": 2, "seed": 5})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "success" and len(body["results"]) <= body["candidates_generated"] <= 3
    assert body["requested"] == {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}
    assert len(body["results"]) == 2
    first = body["results"][0]
    assert first["valid"] and first["hard_violations"] == [] and first["generation_time_ms"] > 0
    assert 5 <= first["seed"] <= 7
    floor = first["floors"][0]
    assert len(floor["room_types"]) == floor["rows"] and {"BED", "BATH", "KIT", "LIV"} <= {
        t for row in floor["room_types"] for t in row}
    # ranked best first: a valid result never comes after an invalid one
    flags = [r["valid"] for r in body["results"]]
    assert flags == sorted(flags, reverse=True)


def test_same_request_same_answer(client):
    payload = {"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 1, "candidates": 2, "seed": 3,
               "avoid_repeats": False}
    a = client.post("/generate", json=payload).json()["results"][0]
    b = client.post("/generate", json=payload).json()["results"][0]
    assert a["seed"] == b["seed"] and a["floors"][0]["room_types"] == b["floors"][0]["room_types"]


def test_repeating_a_request_gives_new_layouts(client):
    payload = {"rooms": {"bedroom": 3, "bathroom": 2}, "floors": 1, "candidates": 4, "top": 1, "seed": 40}
    first = client.post("/generate", json=payload).json()
    second = client.post("/generate", json=payload).json()
    assert second["layouts_already_returned"] > first["layouts_already_returned"]
    a, b = first["results"][0], second["results"][0]
    assert a["floors"][0]["room_types"] != b["floors"][0]["room_types"]
    assert b["distance_to_nearest_other"] >= payload.get("min_distance", 0.10)


def test_returned_layouts_differ_from_each_other(client):
    r = client.post("/generate", json={"rooms": {"bedroom": 3, "bathroom": 2}, "floors": 1, "candidates": 6,
                                       "top": 3, "seed": 100, "avoid_repeats": False, "min_distance": 0.1})
    results = r.json()["results"]
    assert len(results) >= 2
    assert all(x["distance_to_nearest_other"] >= 0.1 for x in results[1:])


def test_a_small_request_keeps_answering_when_its_distinct_layouts_run_out(client):
    """A 2-bedroom house has few visibly different layouts: after they are used up the answer is still a layout (the most
    different one, not identical to an earlier one), not an error."""
    payload = {"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 1, "candidates": 4, "top": 1, "min_distance": 0.5}
    for i in range(3):
        r = client.post("/generate", json={**payload, "seed": 200 + 10 * i})
        assert r.status_code == 200, r.text
    body = r.json()
    assert body["results"][0]["distance_to_nearest_other"] > 0


def test_a_request_that_has_run_out_of_new_layouts_is_409_not_a_repeat(client, monkeypatch):
    import api

    def nothing_new(*args, stats=None, **kwargs):
        stats["generated"] = 4
        return []
    monkeypatch.setattr(api.service, "generate_candidates", nothing_new)
    payload = {"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 1, "candidates": 4}
    client.app.state.history.add(((("BATH", 1), ("BED", 2), ("KIT", 1), ("LIV", 1)), 1), ((("B",),),))
    assert client.post("/generate", json=payload).status_code == 409
    # with nothing known, an empty answer is still the plain "nothing finished" 503
    client.app.state.history.clear()
    assert client.post("/generate", json=payload).status_code == 503


def test_render_returns_png(client):
    r = client.post("/generate", json={"rooms": {"bedroom": 2, "bathroom": 1}, "candidates": 1, "render": True})
    png = base64.b64decode(r.json()["results"][0]["images"][0])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("payload, status", [
    ({"rooms": {"bedroom": 0, "bathroom": 1}}, 422),                       # at least one bedroom
    ({"rooms": {"bedroom": 2, "bathroom": 0}}, 422),                       # at least one bathroom
    ({"rooms": {"bedroom": 2, "bathroom": 1, "kitchen": 0}}, 422),        # at least one kitchen
    ({"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 5}, 422),          # at most 3 floors
    ({"rooms": {"bedroom": 2, "bathroom": 1, "balcony": 1}, "floors": 1}, 422),  # balcony needs an upper floor
    ({"rooms": {"bedroom": 2, "bathroom": 1}, "candidates": 2, "top": 3}, 422),
    ({"rooms": {"bedroom": 2, "bathroom": 5}}, 422),                      # more than 2 bathrooms per bedroom
    ({"rooms": {"bedroom": 8, "bathroom": 9}}, 422),                       # at most 8 bathrooms
    ({"rooms": {"bedroom": 2, "bathroom": 1, "balcony": 4}, "floors": 2}, 422),  # at most 3 balconies
    ({"rooms": {"bedroom": 2, "bathroom": 1, "kitchen": 3}}, 422),        # at most 2 kitchens
    ({}, 422),
])
def test_bad_requests_are_rejected(client, payload, status):
    assert client.post("/generate", json=payload).status_code == status


def test_a_request_is_answered_within_the_time_limit(monkeypatch):
    """A heavy request with a 2 s limit: the answer comes back at the limit (503), it does not wait for the workers."""
    import time
    import api
    monkeypatch.setattr(api, "TIME_LIMIT_SECONDS", 2.0)
    with TestClient(create_app(workers=2)) as c:
        t0 = time.monotonic()
        r = c.post("/generate", json={"rooms": {"bedroom": 8, "bathroom": 8, "kitchen": 1, "balcony": 3},
                                      "floors": 3, "candidates": 4, "seed": 1})
        took = time.monotonic() - t0
    assert r.status_code == 503 and "time limit" in r.json()["detail"]
    assert took < 12.0, took   # the limit plus the client's wait for the pool to shut down


def test_a_timed_out_request_frees_its_workers(monkeypatch):
    """After a request that hit its limit, the workers it was using are stopped and replaced, so the next ordinary
    request is not stuck behind them (a plain process pool cannot stop a running task)."""
    import time
    import api
    with TestClient(create_app(workers=2)) as c:
        monkeypatch.setattr(api, "TIME_LIMIT_SECONDS", 2.0)
        r = c.post("/generate", json={"rooms": {"bedroom": 8, "bathroom": 8, "kitchen": 1, "balcony": 3},
                                      "floors": 3, "candidates": 4, "seed": 1})
        assert r.status_code == 503
        monkeypatch.setattr(api, "TIME_LIMIT_SECONDS", 55.0)
        t0 = time.monotonic()
        ok = c.post("/generate", json={"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 1, "candidates": 2, "seed": 9})
        took = time.monotonic() - t0
        assert ok.status_code == 200 and took < 15.0, (ok.status_code, took)
        assert c.app.state.pool.killed >= 1
