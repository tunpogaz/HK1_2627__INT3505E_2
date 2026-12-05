from datetime import datetime, timezone
import hashlib
import json
import random
import time
import uuid

from flask import Flask, jsonify, request
import requests

from webhook_security import sign_payload

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def build_payment_paid_event(payment: dict) -> dict:
    return {
        "id": f"evt_{uuid.uuid4().hex[:12]}",
        "type": "payment.paid",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data": {
            "payment_id": payment["id"],
            "order_id": payment["order_id"],
            "amount": payment["amount"],
            "currency": payment["currency"],
            "status": payment["status"],
        },
    }


def _compute_backoff_seconds(
    attempt: int,
    base_delay: float,
    retry_after_header: str | None = None,
    jitter_fn=None,
) -> float:
    if retry_after_header:
        try:
            retry_after = float(retry_after_header)
            if retry_after >= 0:
                return retry_after
        except ValueError:
            pass
    jitter = jitter_fn(base_delay) if jitter_fn else random.uniform(0.0, base_delay)
    return base_delay * (2**attempt) + jitter


def deliver_webhook(
    target_url: str,
    event_payload: dict,
    secret: str,
    post_fn=None,
    max_retries: int = 3,
    base_delay: float = 0.05,
    sleep_fn=time.sleep,
    jitter_fn=None,
) -> dict:
    raw_body = json.dumps(event_payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    sender_fn = post_fn or requests.post
    attempt_logs = []

    for attempt in range(max_retries + 1):
        sig_header, _ = sign_payload(secret, raw_body)
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Event-Id": event_payload["id"],
            "X-Webhook-Signature": sig_header,
        }
        try:
            resp = sender_fn(target_url, data=raw_body, headers=headers, timeout=3)
            status_code = resp.status_code
            attempt_logs.append({"attempt": attempt + 1, "status_code": status_code})

            if 200 <= status_code < 300:
                return {
                    "delivered": True,
                    "event_id": event_payload["id"],
                    "attempts": attempt_logs,
                    "final_status": status_code,
                }

            if status_code not in RETRYABLE_STATUS_CODES:
                return {
                    "delivered": False,
                    "event_id": event_payload["id"],
                    "attempts": attempt_logs,
                    "final_status": status_code,
                    "reason": "non_retryable_status",
                }

            retry_after = resp.headers.get("Retry-After") if hasattr(resp, "headers") else None
        except requests.RequestException as exc:
            attempt_logs.append({"attempt": attempt + 1, "error": str(exc)})
            retry_after = None

        if attempt < max_retries:
            wait_s = _compute_backoff_seconds(attempt, base_delay, retry_after, jitter_fn=jitter_fn)
            sleep_fn(wait_s)

    return {
        "delivered": False,
        "event_id": event_payload["id"],
        "attempts": attempt_logs,
        "final_status": attempt_logs[-1].get("status_code"),
        "reason": "max_retries_exhausted",
    }


def create_sender_app(webhook_secret: str = "whsec_demo_secret_2026") -> Flask:
    app = Flask(__name__)
    payments: list[dict] = []
    idempotency_store: dict[str, tuple[str, dict]] = {}
    events_by_payment: dict[str, dict] = {}
    app.config["WEBHOOK_SECRET"] = webhook_secret

    @app.post("/payments")
    def create_payment():
        idem_key = request.headers.get("Idempotency-Key", "").strip()
        if not idem_key:
            return jsonify({"error": "Idempotency-Key header is required"}), 400

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "invalid json payload"}), 400

        order_id = body.get("order_id")
        amount = body.get("amount")
        currency = body.get("currency", "VND")
        if not isinstance(order_id, str) or not order_id.strip():
            return jsonify({"error": "order_id is required"}), 400
        if not isinstance(amount, int) or amount <= 0:
            return jsonify({"error": "positive integer amount is required"}), 400

        canonical = json.dumps(
            {"order_id": order_id.strip(), "amount": amount, "currency": currency},
            sort_keys=True,
        )
        req_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        if idem_key in idempotency_store:
            stored_hash, stored_payment = idempotency_store[idem_key]
            if stored_hash != req_hash:
                return jsonify({"error": "idempotency key reused with different payload"}), 409
            return jsonify(stored_payment), 201, {"X-Idempotency-Replayed": "true"}

        payment = {
            "id": f"p_{len(payments) + 1}",
            "order_id": order_id.strip(),
            "amount": amount,
            "currency": currency,
            "status": "paid",
        }
        payments.append(payment)
        idempotency_store[idem_key] = (req_hash, payment)
        events_by_payment[payment["id"]] = build_payment_paid_event(payment)
        return jsonify(payment), 201

    @app.get("/payments")
    def list_payments():
        return jsonify({"items": payments, "count": len(payments)}), 200

    @app.post("/payments/<payment_id>:dispatchWebhook")
    def dispatch_payment_webhook(payment_id: str):
        event = events_by_payment.get(payment_id)
        if not event:
            return jsonify({"error": "payment not found"}), 404
        body = request.get_json(silent=True) or {}
        target_url = body.get("target_url")
        if not isinstance(target_url, str) or not target_url.startswith(("http://", "https://")):
            return jsonify({"error": "valid target_url is required"}), 400
        result = deliver_webhook(
            target_url=target_url,
            event_payload=event,
            secret=app.config["WEBHOOK_SECRET"],
        )
        code = 200 if result["delivered"] else 502
        return jsonify(result), code

    return app


sender_app = create_sender_app()
