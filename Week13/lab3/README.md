# Week 13 - Lab 3: Middleware Flask đo calls, latency và MAU

Triển khai Lab 3 của Buổi 13: middleware `before_request` / `after_request` ghi nhận sự kiện gọi API vào SQLite qua SQLAlchemy và cung cấp endpoint xem chỉ số.

- `install_analytics(app, db)` trong `analytics.py` đo thời gian xử lý mỗi request, ghi `customer_id` (lấy từ header `X-Customer-Id`, mặc định `"anon"`), `endpoint`, `status`, `latency_ms` và `created_at` vào bảng `api_events`
- Bỏ qua các đường dẫn nội bộ `/health`, `/admin` và `/api/v1/admin`
- `GET /api/v1/admin/metrics` trả số lượt gọi trong ngày (`today_calls`) và số khách hàng duy nhất trong 30 ngày gần nhất (`api_mau_30d`) theo giờ UTC

## Chạy API

```bash
cd Week13/lab3
export FLASK_APP=app.py
../.venv/bin/flask run --port 5000
curl -H "X-Customer-Id: cust_1" http://localhost:5000/api/v1/pricing
curl http://localhost:5000/api/v1/admin/metrics
```

## Chạy kiểm thử

```bash
cd Week13/lab3
../.venv/bin/pytest -v tests/
```
