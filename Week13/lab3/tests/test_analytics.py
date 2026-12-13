from datetime import datetime, timedelta, timezone

import pytest
from flask import Flask
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

from analytics import ApiEvent, Base, install_analytics


@pytest.fixture
def app_and_db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'events.db'}")
    Base.metadata.create_all(engine)
    db = scoped_session(sessionmaker(bind=engine))

    app = Flask(__name__)
    app.config["TESTING"] = True

    @app.get("/api/v1/ping")
    def ping():
        return {"ok": True}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    install_analytics(app, db)
    yield app, db
    db.remove()
    engine.dispose()


@pytest.fixture
def client(app_and_db):
    app, _ = app_and_db
    with app.test_client() as test_client:
        yield test_client


def test_records_calls_and_distinct_customers_skipping_internal_routes(client):
    assert client.get("/api/v1/admin/metrics").get_json() == {
        "today_calls": 0,
        "api_mau_30d": 0,
    }

    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/ping", headers={"X-Customer-Id": "c1"}).status_code == 200
    assert client.get("/api/v1/ping", headers={"X-Customer-Id": "c1"}).status_code == 200
    assert client.get("/api/v1/ping", headers={"X-Customer-Id": "c2"}).status_code == 200
    assert client.get("/api/v1/ping").status_code == 200

    metrics = client.get("/api/v1/admin/metrics")
    assert metrics.status_code == 200
    assert metrics.get_json() == {"today_calls": 4, "api_mau_30d": 3}

    # Calling /api/v1/admin/metrics itself must not add an event.
    assert client.get("/api/v1/admin/metrics").get_json() == {
        "today_calls": 4,
        "api_mau_30d": 3,
    }


def test_metrics_filter_today_and_30_day_windows(app_and_db, client):
    _, db = app_and_db
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add_all(
        [
            ApiEvent(
                customer_id="c_recent",
                endpoint="ping",
                status=200,
                latency_ms=4.2,
                created_at=now - timedelta(days=2),
            ),
            ApiEvent(
                customer_id="c_expired",
                endpoint="ping",
                status=200,
                latency_ms=3.1,
                created_at=now - timedelta(days=40),
            ),
        ]
    )
    db.commit()

    assert client.get("/api/v1/ping", headers={"X-Customer-Id": "c_today"}).status_code == 200
    assert client.get("/api/v1/admin/metrics").get_json() == {
        "today_calls": 1,
        "api_mau_30d": 2,
    }


def test_app_factory_wires_analytics(tmp_path):
    from app import create_app

    application = create_app(db_url=f"sqlite:///{tmp_path / 'demo.db'}")
    application.config["TESTING"] = True
    with application.test_client() as test_client:
        assert test_client.get("/health").status_code == 200
        assert test_client.get("/api/v1/pricing", headers={"X-Customer-Id": "acme"}).status_code == 200
        assert test_client.get("/api/v1/admin/metrics").get_json() == {
            "today_calls": 1,
            "api_mau_30d": 1,
        }
