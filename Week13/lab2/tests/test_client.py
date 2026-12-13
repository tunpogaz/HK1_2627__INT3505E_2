import pytest
from uetshop_sdk import APIError, UetShopClient


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    @property
    def ok(self):
        return 200 <= self.status_code < 300

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


def test_rejects_invalid_api_key():
    with pytest.raises(ValueError, match="sk_test_|sk_live_"):
        UetShopClient(api_key="bad_key")


def test_pricing_and_usage_send_bearer_token(monkeypatch):
    client = UetShopClient(api_key="sk_test_123", base="http://api.local/")
    calls = []

    def fake_request(method, url, timeout=None, **kw):
        calls.append((method, url, timeout, kw))
        if url.endswith("/pricing"):
            return FakeResponse(200, {"v": "2026-08-31", "tiers": {}})
        return FakeResponse(200, {"cid": "c1", "cost_usd": 0.0})

    monkeypatch.setattr(client.session, "request", fake_request)

    assert client.session.headers["Authorization"] == "Bearer sk_test_123"
    assert client.pricing() == {"v": "2026-08-31", "tiers": {}}
    assert client.usage("c1", tier="pro") == {"cid": "c1", "cost_usd": 0.0}
    assert calls[0][:2] == ("GET", "http://api.local/api/v1/pricing")
    assert calls[1][:2] == ("GET", "http://api.local/api/v1/usage/c1")
    assert calls[1][3] == {"params": {"tier": "pro"}}


def test_retries_429_and_5xx_with_exponential_backoff(monkeypatch):
    client = UetShopClient(api_key="sk_live_abc", retries=3)
    responses = iter(
        [
            FakeResponse(429, text="rate limited"),
            FakeResponse(503, text="unavailable"),
            FakeResponse(200, {"v": "2026-08-31"}),
        ]
    )
    sleeps = []

    monkeypatch.setattr(client.session, "request", lambda *a, **kw: next(responses))
    monkeypatch.setattr("uetshop_sdk.client.time.sleep", sleeps.append)

    assert client.pricing() == {"v": "2026-08-31"}
    assert sleeps == [1, 2]


def test_raises_api_error_without_retrying_4xx(monkeypatch):
    client = UetShopClient(api_key="sk_test_abc", retries=3)
    attempts = []

    def fake_request(*a, **kw):
        attempts.append(1)
        return FakeResponse(
            402, {"error": {"code": "card_declined", "message": "Card declined"}}
        )

    monkeypatch.setattr(client.session, "request", fake_request)

    with pytest.raises(APIError) as exc_info:
        client.pricing()

    assert len(attempts) == 1
    assert exc_info.value.code == "card_declined"
    assert exc_info.value.status == 402


def test_handles_non_json_4xx_and_max_retries_exhausted(monkeypatch):
    client = UetShopClient(api_key="sk_test_abc", retries=2)

    monkeypatch.setattr(
        client.session, "request", lambda *a, **kw: FakeResponse(400, text="Bad Request")
    )
    with pytest.raises(APIError) as bad_req:
        client.usage("c1", tier="invalid")
    assert bad_req.value.code == "?"
    assert bad_req.value.status == 400
    assert "Bad Request" in str(bad_req.value)

    sleeps = []
    monkeypatch.setattr(
        client.session, "request", lambda *a, **kw: FakeResponse(500, text="err")
    )
    monkeypatch.setattr("uetshop_sdk.client.time.sleep", sleeps.append)

    with pytest.raises(APIError) as exhausted:
        client.pricing()
    assert exhausted.value.code == "max_retries"
    assert sleeps == [1]
