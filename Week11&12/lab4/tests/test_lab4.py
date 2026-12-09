import json
import threading
import pytest
import requests
from werkzeug.serving import make_server

from receiver import create_receiver_app
from sender import create_sender_app, deliver_webhook
from webhook_security import sign_payload, verify_signature


class _FakeResponse:
    def __init__(self, status_code: int, headers: dict | None = None):
        self.status_code = status_code
        self.headers = headers or {}


def test_idempotency_key_deduplication_and_conflict():
    app = create_sender_app()
    with app.test_client() as client:
        r1 = client.post(
            "/payments",
            headers={"Idempotency-Key": "pay_8f2a"},
            json={"order_id": "ord_1", "amount": 120000},
        )
        assert r1.status_code == 201
        assert r1.get_json()["id"] == "p_1"

        r2 = client.post(
            "/payments",
            headers={"Idempotency-Key": "pay_8f2a"},
            json={"order_id": "ord_1", "amount": 120000},
        )
        assert r2.status_code == 201
        assert r2.get_json()["id"] == "p_1"
        assert r2.headers.get("X-Idempotency-Replayed") == "true"
        assert client.get("/payments").get_json()["count"] == 1

        r_conflict = client.post(
            "/payments",
            headers={"Idempotency-Key": "pay_8f2a"},
            json={"order_id": "ord_1", "amount": 999999},
        )
        assert r_conflict.status_code == 409


def test_webhook_hmac_signature_and_replay_window():
    secret = "whsec_test"
    body = b'{"id":"evt_1","type":"payment.paid"}'
    sig, ts = sign_payload(secret, body, timestamp=1000)

    ok, _ = verify_signature(secret, sig, body, max_age_seconds=300, now=1100)
    assert ok is True

    tampered, reason = verify_signature(secret, sig, b'{"id":"evt_2"}', max_age_seconds=300, now=1100)
    assert tampered is False
    assert reason == "signature mismatch"

    expired, exp_reason = verify_signature(secret, sig, body, max_age_seconds=300, now=ts + 600)
    assert expired is False
    assert exp_reason == "signature timestamp expired"


def test_webhook_retry_backoff_and_retry_after():
    sleep_calls = []
    responses = [
        _FakeResponse(429, {"Retry-After": "2"}),
        _FakeResponse(503),
        _FakeResponse(200),
    ]

    def fake_post(_url, data=None, headers=None, timeout=None):
        return responses.pop(0)

    res = deliver_webhook(
        target_url="http://localhost/webhooks/payments",
        event_payload={"id": "evt_123", "type": "payment.paid"},
        secret="whsec_test",
        post_fn=fake_post,
        max_retries=4,
        base_delay=0.5,
        sleep_fn=sleep_calls.append,
        jitter_fn=lambda _b: 0.1,
    )
    assert res["delivered"] is True
    assert [a["status_code"] for a in res["attempts"]] == [429, 503, 200]
    assert sleep_calls == [2.0, 1.1]


def test_webhook_does_not_retry_client_4xx_errors():
    sleep_calls = []

    def fake_post(_url, data=None, headers=None, timeout=None):
        return _FakeResponse(400)

    res = deliver_webhook(
        target_url="http://localhost/webhooks/payments",
        event_payload={"id": "evt_400", "type": "payment.paid"},
        secret="whsec_test",
        post_fn=fake_post,
        max_retries=3,
        sleep_fn=sleep_calls.append,
    )
    assert res["delivered"] is False
    assert res["reason"] == "non_retryable_status"
    assert len(res["attempts"]) == 1
    assert sleep_calls == []


def test_end_to_end_live_webhook_fail_500_retry_and_dedup():
    secret = "whsec_live_test"
    sender = create_sender_app(webhook_secret=secret)
    receiver = create_receiver_app(webhook_secret=secret, fail_first_n=1)

    sender_srv = make_server("127.0.0.1", 0, sender)
    receiver_srv = make_server("127.0.0.1", 0, receiver)
    threading.Thread(target=sender_srv.serve_forever, daemon=True).start()
    threading.Thread(target=receiver_srv.serve_forever, daemon=True).start()

    sender_url = f"http://127.0.0.1:{sender_srv.server_port}"
    receiver_url = f"http://127.0.0.1:{receiver_srv.server_port}"

    try:
        pay_res = requests.post(
            f"{sender_url}/payments",
            headers={"Idempotency-Key": "pay_e2e_1"},
            json={"order_id": "ord_99", "amount": 500000, "currency": "VND"},
            timeout=5,
        )
        assert pay_res.status_code == 201
        payment_id = pay_res.json()["id"]

        dispatch1 = requests.post(
            f"{sender_url}/payments/{payment_id}:dispatchWebhook",
            json={"target_url": f"{receiver_url}/webhooks/payments"},
            timeout=10,
        )
        assert dispatch1.status_code == 200
        d1_body = dispatch1.json()
        assert d1_body["delivered"] is True
        assert [a["status_code"] for a in d1_body["attempts"]] == [500, 200]

        dispatch2 = requests.post(
            f"{sender_url}/payments/{payment_id}:dispatchWebhook",
            json={"target_url": f"{receiver_url}/webhooks/payments"},
            timeout=10,
        )
        assert dispatch2.status_code == 200

        rev = requests.get(f"{receiver_url}/merchant/revenue", timeout=5).json()
        assert rev["attempts"] == 3
        assert rev["revenue"] == 500000
        assert len(rev["processed_event_ids"]) == 1
        assert len(rev["ledger"]) == 1
    finally:
        sender_srv.shutdown()
        receiver_srv.shutdown()
