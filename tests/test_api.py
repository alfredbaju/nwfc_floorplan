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
    assert body["status"] == "success" and body["candidates_generated"] == 3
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
    payload = {"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 1, "candidates": 2, "seed": 3}
    a = client.post("/generate", json=payload).json()["results"][0]
    b = client.post("/generate", json=payload).json()["results"][0]
    assert a["seed"] == b["seed"] and a["floors"][0]["room_types"] == b["floors"][0]["room_types"]


def test_render_returns_png(client):
    r = client.post("/generate", json={"rooms": {"bedroom": 2, "bathroom": 1}, "candidates": 1, "render": True})
    png = base64.b64decode(r.json()["results"][0]["images"][0])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("payload, status", [
    ({"rooms": {"bedroom": 0, "bathroom": 1}}, 422),                       # at least one bedroom
    ({"rooms": {"bedroom": 2, "bathroom": 1}, "floors": 5}, 422),          # at most 3 floors
    ({"rooms": {"bedroom": 2, "bathroom": 1, "balcony": 1}, "floors": 1}, 422),  # balcony needs an upper floor
    ({"rooms": {"bedroom": 2, "bathroom": 1}, "candidates": 2, "top": 3}, 422),
    ({}, 422),
])
def test_bad_requests_are_rejected(client, payload, status):
    assert client.post("/generate", json=payload).status_code == status
