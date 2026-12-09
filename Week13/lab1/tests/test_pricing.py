import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_pricing_200(client):
    res = client.get("/api/v1/pricing")
    assert res.status_code == 200
    assert res.headers["Cache-Control"] == "public, max-age=60"
    assert set(res.get_json()["tiers"].keys()) == {"free", "pro", "ent"}


def test_version_match(client):
    res = client.get("/api/v1/pricing")
    assert res.headers["X-Pricing-Version"] == "2026-08-31"
    assert res.get_json()["v"] == "2026-08-31"


def test_free_zero(client):
    res = client.get("/api/v1/usage/c1?tier=free")
    assert res.status_code == 200
    assert res.headers["Cache-Control"] == "no-store"
    assert res.get_json() == {
        "cid": "c1",
        "calls": 0,
        "cost_usd": 0.0,
        "v": "2026-08-31",
    }


def test_usage_overage_and_invalid_tier(client, monkeypatch):
    import app as pricing_app

    monkeypatch.setitem(pricing_app.USAGE_COUNTS, "c2", 12_500)
    res = client.get("/api/v1/usage/c2?tier=free")
    assert res.status_code == 200
    assert res.get_json()["cost_usd"] == 1.25

    assert client.get("/api/v1/usage/c2?tier=unknown").status_code == 400
