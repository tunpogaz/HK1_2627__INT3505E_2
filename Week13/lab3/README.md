# Week 13 - Lab 3: Middleware Flask đo calls, latency và MAU

- `install_analytics` trong `analytics.py` đo thời gian xử lý từng request qua `before_request` và `after_request`
- Ghi `customer_id` từ header `X-Customer-Id` hoặc `"anon"` nếu thiếu, cùng `endpoint`, `status`, `latency_ms` và `created_at` vào bảng `api_events` trên SQLite qua SQLAlchemy
- Bỏ qua các đường dẫn nội bộ `/health`, `/admin` và `/api/v1/admin`
- `GET /api/v1/admin/metrics` trả `today_calls` trong ngày và `api_mau_30d` trong 30 ngày gần nhất theo giờ UTC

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
