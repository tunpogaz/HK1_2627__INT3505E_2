import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_healthz_endpoint(client):
    """Kiểm tra Liveness probe: GET /healthz phải trả về 200 OK."""
    response = client.get("/healthz")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "api"


def test_readyz_endpoint(client):
    """Kiểm tra Readiness probe: GET /readyz phải trả về 200 OK khi sẵn sàng nhận traffic."""
    response = client.get("/readyz")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ready"
    assert data["ready"] is True


def test_index_endpoint(client):
    """Kiểm tra trang chủ của API."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.get_json()
    assert data["service"] == "Flask Production API"
    assert data["version"] == "1.0.0"


def test_info_endpoint(client):
    """Kiểm tra endpoint trả về thông tin cấu hình môi trường."""
    response = client.get("/api/v1/info")
    assert response.status_code == 200
    data = response.get_json()
    assert "environment" in data
    assert "release" in data


def test_not_found_endpoint(client):
    """Kiểm tra route không tồn tại trả về mã lỗi 404."""
    response = client.get("/invalid-route-404")
    assert response.status_code == 404
