import argparse
import random
import time
import requests


def run_traffic(base_url: str, duration_seconds: int, slow_mode: bool) -> None:
    deadline = time.time() + duration_seconds
    sent = 0
    while time.time() < deadline:
        roll = random.random()
        try:
            if slow_mode or roll < 0.15:
                r = requests.post(
                    f"{base_url}/orders",
                    json={"item": "Monitor", "amount": 1, "delay": 1.25},
                    timeout=5,
                )
            elif roll < 0.25:
                r = requests.post(
                    f"{base_url}/orders",
                    json={"simulate_error": True},
                    timeout=5,
                )
            elif roll < 0.65:
                r = requests.get(f"{base_url}/orders", timeout=5)
            else:
                r = requests.post(
                    f"{base_url}/orders",
                    json={"item": f"Item-{sent}", "amount": 1},
                    timeout=5,
                )
            sent += 1
            print(f"[{sent}] {r.request.method} {r.request.path_url} -> {r.status_code}")
        except requests.RequestException as exc:
            print(f"Request error: {exc}")
        time.sleep(0.25)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--slow", action="store_true")
    args = parser.parse_args()
    run_traffic(args.url, args.duration, args.slow)
