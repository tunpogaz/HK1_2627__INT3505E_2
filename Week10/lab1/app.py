import os
from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/")
def index():
    """Endpoint trang chủ của service."""
    return jsonify({
        "service": "Flask Production API",
        "version": "1.0.0",
        "description": "Lab 1 - Week 10: CI/CD Pipeline & Multi-stage Docker Container"
    }), 200


@app.route("/healthz")
def healthz():
    """Liveness probe: Kiểm tra tiến trình có sống và phản hồi bình thường không."""
    return jsonify({
        "status": "healthy",
        "service": "api"
    }), 200


@app.route("/readyz")
def readyz():
    """Readiness probe: Kiểm tra service đã sẵn sàng tiếp nhận traffic thật hay chưa."""
    # Tại đây có thể kiểm tra kết nối Database, Redis, phụ thuộc thiết yếu
    return jsonify({
        "status": "ready",
        "ready": True
    }), 200


@app.route("/api/v1/info")
def info():
    """Endpoint thông tin cấu hình môi trường."""
    return jsonify({
        "environment": os.environ.get("FLASK_ENV", "production"),
        "release": os.environ.get("GIT_SHA", "latest")
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
