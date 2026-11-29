import os
import time
from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0))

ORDERS = [
    {"id": 1, "item": "Laptop", "amount": 1, "status": "completed"},
    {"id": 2, "item": "Keyboard", "amount": 2, "status": "processing"},
]


@app.get("/health")
@metrics.do_not_track()
def health():
    return "ok", 200


@app.get("/healthz")
@metrics.do_not_track()
def healthz():
    return jsonify({"status": "healthy", "service": "flask-red-api"}), 200


@app.get("/orders")
def list_orders():
    delay_raw = request.args.get("delay", "0")
    try:
        delay = min(max(float(delay_raw), 0.0), 3.0)
    except ValueError:
        return jsonify({"error": "invalid delay"}), 400
    if delay > 0:
        time.sleep(delay)
    return jsonify({"items": ORDERS, "total": len(ORDERS)}), 200


@app.post("/orders")
def create_order():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "invalid json payload"}), 400

    if payload.get("simulate_error") is True:
        return jsonify({"error": "simulated internal server error"}), 500

    delay = payload.get("delay", 0)
    if isinstance(delay, (int, float)) and delay > 0:
        time.sleep(min(float(delay), 3.0))

    item = payload.get("item")
    amount = payload.get("amount", 1)
    if not isinstance(item, str) or not item.strip():
        return jsonify({"error": "invalid item"}), 400
    if not isinstance(amount, int) or amount < 1:
        return jsonify({"error": "invalid amount"}), 400

    order = {
        "id": len(ORDERS) + 1,
        "item": item.strip(),
        "amount": amount,
        "status": "created",
    }
    ORDERS.append(order)
    return jsonify(order), 201


@app.get("/orders/<int:order_id>")
def get_order(order_id: int):
    for order in ORDERS:
        if order["id"] == order_id:
            return jsonify(order), 200
    return jsonify({"error": "order not found"}), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=False)
