import pytest

from app import create_app


@pytest.fixture
def make_client(tmp_path):
    def _factory(rate_limit="60 per minute", api_keys=None):
        keys = api_keys or {"sk_test_demo": "cust_demo", "sk_live_acme": "cust_acme"}
        application = create_app(
            db_url=f"sqlite:///{tmp_path / 'mvp.db'}",
            api_keys=keys,
            rate_limit=rate_limit,
        )
        application.config["TESTING"] = True
        return application.test_client()

    return _factory


@pytest.fixture
def client(make_client):
    with make_client() as test_client:
        yield test_client


def test_health_is_public(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_missing_and_invalid_api_key_return_401(client):
    missing = client.get("/api/v1/verifications")
    assert missing.status_code == 401
    assert missing.get_json()["error"]["code"] == "unauthorized"

    invalid = client.get("/api/v1/verifications", headers={"X-API-Key": "wrong_key"})
    assert invalid.status_code == 401
    assert invalid.get_json()["error"]["code"] == "unauthorized"


def test_create_verification_valid_company_and_branch_tax_id(client):
    headers = {"X-API-Key": "sk_test_demo"}
    res = client.post(
        "/api/v1/verifications",
        headers=headers,
        json={
            "tax_id": "0100112437",
            "invoice_serial": "1C25TAA",
            "invoice_number": "00012345",
            "amount_vnd": 15_000_000,
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["tax_id"] == "0100112437"
    assert data["is_valid"] is True
    assert data["status"] == "valid"
    assert data["entity_type"] == "enterprise"
    assert data["province_code"] == "01"
    assert data["province_name"] == "Ha Noi"
    assert data["checksum_expected"] == 7
    assert data["invoice_valid"] is True
    assert data["id"].startswith("ver_")

    branch = client.post(
        "/api/v1/verifications",
        headers=headers,
        json={"tax_id": "0300588569-002"},
    )
    assert branch.status_code == 201
    branch_data = branch.get_json()
    assert branch_data["is_valid"] is True
    assert branch_data["entity_type"] == "branch"
    assert branch_data["province_code"] == "03"
    assert branch_data["province_name"] == "TP. Ho Chi Minh"


def test_create_verification_checksum_mismatch_and_invalid_input(client):
    headers = {"X-API-Key": "sk_test_demo"}
    mismatch = client.post(
        "/api/v1/verifications",
        headers=headers,
        json={"tax_id": "0100112438"},
    )
    assert mismatch.status_code == 201
    body = mismatch.get_json()
    assert body["is_valid"] is False
    assert body["status"] == "invalid"
    assert body["reason"] == "checksum_mismatch"
    assert body["checksum_expected"] == 7

    for bad_payload in [{}, {"tax_id": "abc"}, {"tax_id": "0100112437", "amount_vnd": -100}]:
        bad = client.post("/api/v1/verifications", headers=headers, json=bad_payload)
        assert bad.status_code == 400
        assert bad.get_json()["error"]["code"] == "validation_error"


def test_list_verifications_filters_status_and_isolates_customer(client):
    demo = {"X-API-Key": "sk_test_demo"}
    acme = {"X-API-Key": "sk_live_acme"}

    client.post("/api/v1/verifications", headers=demo, json={"tax_id": "0100112437"})
    client.post("/api/v1/verifications", headers=demo, json={"tax_id": "0100112438"})
    client.post("/api/v1/verifications", headers=acme, json={"tax_id": "0101245486"})

    all_demo = client.get("/api/v1/verifications", headers=demo)
    assert all_demo.status_code == 200
    assert all_demo.get_json()["total"] == 2
    assert len(all_demo.get_json()["items"]) == 2

    valid_only = client.get("/api/v1/verifications?status=valid", headers=demo)
    assert valid_only.status_code == 200
    assert valid_only.get_json()["total"] == 1
    assert valid_only.get_json()["items"][0]["tax_id"] == "0100112437"

    assert client.get("/api/v1/verifications?status=unknown", headers=demo).status_code == 400


def test_get_verification_by_id_and_404(client):
    demo = {"X-API-Key": "sk_test_demo"}
    acme = {"X-API-Key": "sk_live_acme"}

    created = client.post("/api/v1/verifications", headers=demo, json={"tax_id": "0101245486"})
    vid = created.get_json()["id"]

    fetched = client.get(f"/api/v1/verifications/{vid}", headers=demo)
    assert fetched.status_code == 200
    assert fetched.get_json()["tax_id"] == "0101245486"

    # Cross-tenant lookup must return 404.
    assert client.get(f"/api/v1/verifications/{vid}", headers=acme).status_code == 404
    missing = client.get("/api/v1/verifications/ver_missing", headers=demo)
    assert missing.status_code == 404
    assert missing.get_json()["error"]["code"] == "not_found"


def test_invalid_invoice_serial_returns_400(client):
    res = client.post(
        "/api/v1/verifications",
        headers={"X-API-Key": "sk_test_demo"},
        json={"tax_id": "0100112437", "invoice_serial": "BAD-SERIAL"},
    )
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "validation_error"


def test_rate_limit_headers_and_429_per_api_key(make_client):
    with make_client(rate_limit="2 per minute") as limited:
        demo = {"X-API-Key": "sk_test_demo"}
        acme = {"X-API-Key": "sk_live_acme"}

        first = limited.get("/api/v1/verifications", headers=demo)
        assert first.status_code == 200
        assert first.headers["X-RateLimit-Remaining"] == "1"

        second = limited.get("/api/v1/verifications", headers=demo)
        assert second.status_code == 200
        assert second.headers["X-RateLimit-Remaining"] == "0"

        blocked = limited.get("/api/v1/verifications", headers=demo)
        assert blocked.status_code == 429
        assert blocked.headers["X-RateLimit-Remaining"] == "0"
        assert blocked.get_json()["error"]["code"] == "rate_limit_exceeded"

        other_key = limited.get("/api/v1/verifications", headers=acme)
        assert other_key.status_code == 200
        assert other_key.headers["X-RateLimit-Remaining"] == "1"


def test_analytics_middleware_records_calls_mau_and_error_rate(client):
    demo = {"X-API-Key": "sk_test_demo"}
    acme = {"X-API-Key": "sk_live_acme"}

    assert client.get("/health").status_code == 200
    assert client.post("/api/v1/verifications", headers=demo, json={"tax_id": "0100112437"}).status_code == 201
    assert client.get("/api/v1/verifications", headers=demo).status_code == 200
    assert client.post("/api/v1/verifications", headers=acme, json={"tax_id": "bad"}).status_code == 400

    metrics = client.get("/api/v1/admin/metrics", headers=demo)
    assert metrics.status_code == 200
    body = metrics.get_json()
    assert body["today_calls"] == 3
    assert body["api_mau_30d"] == 2
    assert body["error_rate_pct"] == 33.33
    assert body["avg_latency_ms"] >= 0

    # Reading admin metrics must not record itself as an API call.
    assert client.get("/api/v1/admin/metrics", headers=demo).get_json()["today_calls"] == 3
