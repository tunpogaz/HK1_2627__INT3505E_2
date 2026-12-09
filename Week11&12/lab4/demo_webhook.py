import threading
import requests
from werkzeug.serving import make_server

from receiver import create_receiver_app
from sender import create_sender_app


def _start_server(app):
    server = make_server("127.0.0.1", 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}"


def main():
    secret = "whsec_demo_secret_2026"
    sender = create_sender_app(webhook_secret=secret)
    receiver = create_receiver_app(webhook_secret=secret, fail_first_n=1)

    sender_srv, sender_url = _start_server(sender)
    receiver_srv, receiver_url = _start_server(receiver)

    try:
        r1 = requests.post(
            f"{sender_url}/payments",
            headers={"Idempotency-Key": "pay_8f2a"},
            json={"order_id": "ord_100", "amount": 250000, "currency": "VND"},
            timeout=5,
        )
        r2 = requests.post(
            f"{sender_url}/payments",
            headers={"Idempotency-Key": "pay_8f2a"},
            json={"order_id": "ord_100", "amount": 250000, "currency": "VND"},
            timeout=5,
        )
        print("1. Idempotency-Key first call:", r1.status_code, r1.json())
        print("2. Idempotency-Key replay call:", r2.status_code, r2.json(), "replayed=", r2.headers.get("X-Idempotency-Replayed"))

        payment_id = r1.json()["id"]
        d1 = requests.post(
            f"{sender_url}/payments/{payment_id}:dispatchWebhook",
            json={"target_url": f"{receiver_url}/webhooks/payments"},
            timeout=10,
        )
        print("3. Webhook dispatch with initial 500 then retry:", d1.status_code, d1.json())

        d2 = requests.post(
            f"{sender_url}/payments/{payment_id}:dispatchWebhook",
            json={"target_url": f"{receiver_url}/webhooks/payments"},
            timeout=10,
        )
        print("4. Duplicate webhook delivery:", d2.status_code, d2.json())

        rev = requests.get(f"{receiver_url}/merchant/revenue", timeout=5)
        print("5. Merchant revenue state:", rev.status_code, rev.json())
    finally:
        sender_srv.shutdown()
        receiver_srv.shutdown()


if __name__ == "__main__":
    main()
