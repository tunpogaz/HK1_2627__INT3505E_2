import json
import os
import yaml
import pytest

from app import app

BASE_DIR = os.path.dirname(os.path.dirname(__file__))


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_health_endpoints(client):
    assert client.get("/health").status_code == 200
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.get_json()["status"] == "healthy"


def test_orders_crud_and_error_simulation(client):
    res_list = client.get("/orders")
    assert res_list.status_code == 200
    assert res_list.get_json()["total"] >= 2

    res_create = client.post("/orders", json={"item": "Mouse", "amount": 2})
    assert res_create.status_code == 201
    created_id = res_create.get_json()["id"]

    res_get = client.get(f"/orders/{created_id}")
    assert res_get.status_code == 200
    assert res_get.get_json()["item"] == "Mouse"

    assert client.get("/orders/99999").status_code == 404

    res_err = client.post("/orders", json={"simulate_error": True})
    assert res_err.status_code == 500


def test_prometheus_metrics_exposed(client):
    client.get("/orders")
    client.post("/orders", json={"item": "Desk", "amount": 1})

    res = client.get("/metrics")
    assert res.status_code == 200
    body = res.get_data(as_text=True)

    assert "flask_http_request_duration_seconds_bucket" in body
    assert "flask_http_request_duration_seconds_sum" in body
    assert "flask_http_request_duration_seconds_count" in body
    assert "flask_http_request_total" in body


def test_prometheus_and_alert_configs_valid():
    prom_path = os.path.join(BASE_DIR, "prometheus", "prometheus.yml")
    alert_path = os.path.join(BASE_DIR, "prometheus", "rules", "alert.yml")

    with open(prom_path, "r", encoding="utf-8") as f:
        prom_cfg = yaml.safe_load(f)

    assert prom_cfg["global"]["scrape_interval"] == "10s"
    assert "/etc/prometheus/rules/alert.yml" in prom_cfg["rule_files"]
    jobs = {j["job_name"]: j for j in prom_cfg["scrape_configs"]}
    assert "flask-api" in jobs
    assert jobs["flask-api"]["metrics_path"] == "/metrics"
    assert "app:8000" in jobs["flask-api"]["static_configs"][0]["targets"]

    with open(alert_path, "r", encoding="utf-8") as f:
        alert_cfg = yaml.safe_load(f)

    rules = alert_cfg["groups"][0]["rules"]
    assert any(
        r["alert"] == "ApiP95High"
        and "flask_http_request_duration_seconds_bucket" in r["expr"]
        for r in rules
    )


def test_grafana_dashboard_has_four_red_panels():
    dash_path = os.path.join(BASE_DIR, "grafana", "dashboards", "red_dashboard.json")
    with open(dash_path, "r", encoding="utf-8") as f:
        dash = json.load(f)

    panels = dash["panels"]
    assert len(panels) == 4
    titles = [p["title"] for p in panels]
    assert any("Rate" in t for t in titles)
    assert any("Errors" in t for t in titles)
    assert any("p95" in t for t in titles)
    assert any("p50" in t or "Breakdown" in t for t in titles)
