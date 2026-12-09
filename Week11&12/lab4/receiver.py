from flask import Flask, jsonify, request

from webhook_security import verify_signature


def create_receiver_app(
    webhook_secret: str = "whsec_demo_secret_2026",
    fail_first_n: int = 1,
) -> Flask:
    app = Flask(__name__)
    app.config["WEBHOOK_SECRET"] = webhook_secret
    app.config["FAIL_FIRST_N"] = fail_first_n

    state = {
        "attempts": 0,
        "revenue": 0,
        "processed_event_ids": set(),
        "ledger": [],
    }

    @app.post("/webhooks/payments")
    def receive_payment_webhook():
        raw_body = request.get_data()
        sig_header = request.headers.get("X-Webhook-Signature", "")
        valid, reason = verify_signature(app.config["WEBHOOK_SECRET"], sig_header, raw_body)
        if not valid:
            return jsonify({"error": reason}), 401

        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not isinstance(payload.get("id"), str):
            return jsonify({"error": "invalid webhook payload"}), 400

        state["attempts"] += 1
        if state["attempts"] <= app.config["FAIL_FIRST_N"]:
            return jsonify({"error": "temporary downstream failure", "attempt": state["attempts"]}), 500

        event_id = payload["id"]
        if event_id in state["processed_event_ids"]:
            return jsonify({"status": "duplicate_ignored", "event_id": event_id}), 200

        data = payload.get("data", {})
        amount = data.get("amount", 0)
        if not isinstance(amount, int) or amount <= 0:
            return jsonify({"error": "invalid payment amount"}), 400

        state["processed_event_ids"].add(event_id)
        if payload.get("type") == "payment.paid":
            state["revenue"] += amount
            state["ledger"].append(
                {
                    "event_id": event_id,
                    "payment_id": data.get("payment_id"),
                    "amount": amount,
                }
            )

        return jsonify({"status": "processed", "event_id": event_id, "revenue": state["revenue"]}), 200

    @app.get("/merchant/revenue")
    def get_revenue():
        return (
            jsonify(
                {
                    "attempts": state["attempts"],
                    "revenue": state["revenue"],
                    "processed_event_ids": sorted(state["processed_event_ids"]),
                    "ledger": state["ledger"],
                }
            ),
            200,
        )

    return app


receiver_app = create_receiver_app()
