# Week 13 - Lab 1: Pricing và Usage endpoints

- `GET /api/v1/pricing` trả bảng giá 3 tier, header `X-Pricing-Version` và `Cache-Control: public, max-age=60`
- `GET /api/v1/usage/<cid>?tier=free` tính chi phí vượt quota theo khách hàng, trả `Cache-Control: no-store` và trả `400` khi tier không hợp lệ

## Chạy API

```bash
cd Week13/lab1
export FLASK_APP=app.py
../.venv/bin/flask run --port 5000
curl -i http://localhost:5000/api/v1/pricing
curl -i "http://localhost:5000/api/v1/usage/c1?tier=free"
```

## Chạy kiểm thử

```bash
cd Week13/lab1
../.venv/bin/pytest -v tests/
```
