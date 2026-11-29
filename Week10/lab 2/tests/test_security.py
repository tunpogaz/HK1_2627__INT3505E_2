import os
import subprocess
import sys

import jwt as pyjwt
import pytest

os.environ.setdefault("FLASK_SECRET_KEY", "test-flask-secret-key-32-bytes-minimum")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-32-bytes-minimum!!")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("RATELIMIT_STORAGE_URI", "memory://")
os.environ.setdefault("FORCE_HTTPS", "false")

from auth import REVOKED_TOKEN_JTIS
from app import app, db, limiter, seed_database


@pytest.fixture(scope="module")
def client():
    app.config["TESTING"] = True
    with app.app_context():
        db.create_all()
        seed_database()
        with app.test_client() as test_client:
            yield test_client
        db.drop_all()


@pytest.fixture(autouse=True)
def reset_state():
    REVOKED_TOKEN_JTIS.clear()
    limiter.reset()


def _login(client, email: str, password: str, ip: str = "10.0.0.1"):
    return client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        environ_base={"REMOTE_ADDR": ip},
    )


def test_missing_secret_env_fails_fast():
    clean_env = {"PATH": os.environ.get("PATH", "")}
    proc = subprocess.run(
        [sys.executable, "-c", "from app import create_app; create_app()"],
        env=clean_env,
        capture_output=True,
        text=True,
        cwd=os.path.dirname(os.path.dirname(__file__)),
    )
    assert proc.returncode != 0
    assert "Missing required environment variable" in proc.stderr


def test_debug_disabled_and_sanitized_404():
    assert app.config["DEBUG"] is False
    with app.test_client() as c:
        res = c.get("/non-existent-route")
        assert res.status_code == 404
        body = res.get_json()
        assert body["code"] == "NOT_FOUND"
        assert "Traceback" not in res.get_data(as_text=True)


def test_talisman_security_headers_and_no_store(client):
    res = _login(client, "alice@vnu.edu.vn", "AlicePass123!", ip="10.0.0.2")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert "default-src 'none'" in res.headers.get("Content-Security-Policy", "")
    assert "no-store" in res.headers.get("Cache-Control", "")
    assert "Server" not in res.headers


def test_hsts_header_when_https_proxied(client):
    res = client.get("/healthz", headers={"X-Forwarded-Proto": "https"})
    assert res.status_code == 200
    hsts = res.headers.get("Strict-Transport-Security", "")
    assert "max-age=31536000" in hsts
    assert "includeSubDomains" in hsts


def test_login_rate_limit_by_ip(client):
    for _ in range(5):
        res = _login(client, "alice@vnu.edu.vn", "WrongPass!", ip="10.0.0.99")
        assert res.status_code == 401
        assert "X-RateLimit-Limit" in res.headers

    res6 = _login(client, "alice@vnu.edu.vn", "WrongPass!", ip="10.0.0.99")
    assert res6.status_code == 429
    assert res6.get_json()["code"] == "RATE_LIMIT_EXCEEDED"
    assert "Retry-After" in res6.headers


def test_create_post_rate_limit_per_verified_user(client):
    alice_token = _login(client, "alice@vnu.edu.vn", "AlicePass123!", ip="10.0.0.10").get_json()["accessToken"]
    bob_token = _login(client, "bob@vnu.edu.vn", "BobPass123!", ip="10.0.0.10").get_json()["accessToken"]

    for i in range(10):
        res = client.post(
            "/api/v1/posts",
            headers={"Authorization": f"Bearer {alice_token}"},
            json={"title": f"Post {i}", "content": "Valid content"},
            environ_base={"REMOTE_ADDR": "10.0.0.10"},
        )
        assert res.status_code == 201

    res11 = client.post(
        "/api/v1/posts",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "Over limit", "content": "Should fail"},
        environ_base={"REMOTE_ADDR": "10.0.0.10"},
    )
    assert res11.status_code == 429

    res_bob = client.post(
        "/api/v1/posts",
        headers={"Authorization": f"Bearer {bob_token}"},
        json={"title": "Bob post", "content": "Bob should not be blocked"},
        environ_base={"REMOTE_ADDR": "10.0.0.10"},
    )
    assert res_bob.status_code == 201


def test_jwt_missing_invalid_and_expired(client):
    res_missing = client.post("/api/v1/posts", json={"title": "A", "content": "B"})
    assert res_missing.status_code == 401

    res_invalid = client.post(
        "/api/v1/posts",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={"title": "A", "content": "B"},
    )
    assert res_invalid.status_code == 401

    expired = pyjwt.encode(
        {"sub": "1", "exp": 1000000000, "type": "access", "scopes": ["posts:write"]},
        os.environ["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    res_exp = client.post(
        "/api/v1/posts",
        headers={"Authorization": f"Bearer {expired}"},
        json={"title": "A", "content": "B"},
    )
    assert res_exp.status_code == 401
    assert res_exp.get_json()["code"] == "TOKEN_EXPIRED"


def test_input_validation_and_mass_assignment_blocked(client):
    token = _login(client, "alice@vnu.edu.vn", "AlicePass123!", ip="10.0.0.20").get_json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    res_blank = client.post("/api/v1/posts", headers=headers, json={"title": "   ", "content": "ok"})
    assert res_blank.status_code == 400
    assert res_blank.get_json()["code"] == "VALIDATION_ERROR"

    res_type = client.post("/api/v1/posts", headers=headers, json={"title": 12345, "content": "ok"})
    assert res_type.status_code == 400

    res_mass = client.post(
        "/api/v1/posts",
        headers=headers,
        json={"title": "Hack", "content": "Mass assignment", "author_id": 999},
    )
    assert res_mass.status_code == 400
    assert "author_id" in res_mass.get_json()["errors"]


def test_crud_and_bola_protection(client):
    alice_token = _login(client, "alice@vnu.edu.vn", "AlicePass123!", ip="10.0.0.30").get_json()["accessToken"]
    bob_token = _login(client, "bob@vnu.edu.vn", "BobPass123!", ip="10.0.0.31").get_json()["accessToken"]
    guest_token = _login(client, "guest@vnu.edu.vn", "GuestPass123!", ip="10.0.0.32").get_json()["accessToken"]

    res_guest = client.post(
        "/api/v1/posts",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"title": "Guest", "content": "No scope"},
    )
    assert res_guest.status_code == 403
    assert res_guest.get_json()["code"] == "INSUFFICIENT_SCOPE"

    created = client.post(
        "/api/v1/posts",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "Alice Secret Note", "content": "Top secret", "visibility": "private"},
    )
    assert created.status_code == 201
    post_id = created.get_json()["id"]

    assert client.get(f"/api/v1/posts/{post_id}", headers={"Authorization": f"Bearer {alice_token}"}).status_code == 200

    assert client.get(f"/api/v1/posts/{post_id}", headers={"Authorization": f"Bearer {bob_token}"}).status_code == 403
    assert (
        client.patch(
            f"/api/v1/posts/{post_id}",
            headers={"Authorization": f"Bearer {bob_token}"},
            json={"title": "Hacked by Bob"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/posts/{post_id}", headers={"Authorization": f"Bearer {bob_token}"}).status_code == 403

    updated = client.patch(
        f"/api/v1/posts/{post_id}",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "Alice Updated Note"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["title"] == "Alice Updated Note"

    deleted = client.delete(f"/api/v1/posts/{post_id}", headers={"Authorization": f"Bearer {alice_token}"})
    assert deleted.status_code == 200
    assert deleted.get_json()["deleted"] is True
    assert client.get(f"/api/v1/posts/{post_id}", headers={"Authorization": f"Bearer {alice_token}"}).status_code == 404
