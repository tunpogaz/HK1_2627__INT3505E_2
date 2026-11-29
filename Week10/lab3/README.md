# Week 10 - Lab 3: Monitoring Flask API với Prometheus và Grafana

Triển khai hệ thống quan sát RED metrics cho Flask API sử dụng `prometheus_flask_exporter`, Prometheus và Grafana.

---

## 1. Cấu trúc thư mục

- `app.py`: Flask API tích hợp `PrometheusMetrics` lộ `/metrics`, `/orders`, `/health`, `/healthz`
- `Dockerfile`: Multi-stage Docker image chạy Gunicorn trên cổng 8000
- `docker-compose.yml`: Khởi chạy 3 service gồm `app`, `prometheus` và `grafana`
- `prometheus/prometheus.yml`: Cấu hình scrape `app:8000/metrics` mỗi 10 giây và nạp alert rules
- `prometheus/rules/alert.yml`: Alert rule `ApiP95High` cảnh báo khi p95 latency vượt 1 giây trong 5 phút
- `grafana/provisioning/datasources/prometheus.yml`: Tự động khai báo datasource Prometheus cho Grafana
- `grafana/provisioning/dashboards/dashboard.yml`: Tự động nạp dashboard từ thư mục `grafana/dashboards`
- `grafana/dashboards/red_dashboard.json`: Dashboard Grafana gồm 4 panel RED là Rate, Errors 5xx %, Duration p95 và Duration p50/p95/p99
- `simulate_traffic.py`: Script tạo traffic bình thường, request lỗi 500 và request chậm để quan sát trên Grafana
- `tests/test_metrics.py`: Kiểm thử API, `/metrics`, file cấu hình Prometheus, Alert rule và Dashboard JSON

---

## 2. Chạy kiểm thử cục bộ

```bash
cd Week10/lab3
.venv/bin/pytest tests/ -v
```

---

## 3. Khởi chạy toàn bộ stack với Docker Compose và xuất PNG Dashboard

1. Khởi động Docker Desktop trên máy, sau đó chạy:

```bash
cd Week10/lab3
docker compose up -d --build
```

2. Sinh traffic mẫu để Prometheus thu thập dữ liệu:

```bash
.venv/bin/python simulate_traffic.py --url http://127.0.0.1:8000 --duration 40
```

Nếu muốn kích hoạt ngưỡng chậm để kiểm tra alert `ApiP95High`:

```bash
.venv/bin/python simulate_traffic.py --url http://127.0.0.1:8000 --duration 60 --slow
```

3. Kiểm tra Prometheus và Grafana:
- Prometheus Targets: `http://localhost:9090/targets`
- Prometheus Alerts: `http://localhost:9090/alerts`
- Grafana UI: `http://localhost:3000` với tài khoản `admin` và mật khẩu `admin`, mở dashboard **Flask API - RED Monitoring Dashboard** rồi chọn Share và xuất ảnh PNG hoặc chụp màn hình 4 panel RED.
