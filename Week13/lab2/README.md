# Week 13 - Lab 2: Đóng gói Flask API thành pip-installable SDK

Triển khai Lab 2 của Buổi 13: đóng gói API từ Lab 1 thành gói Python `uetshop-sdk` cài được qua `pip`.

- `UetShopClient` ẩn URL, header `Authorization: Bearer <api_key>`, timeout và ép định dạng khóa `sk_test_` hoặc `sk_live_`
- Tự động retry với exponential backoff (`1s`, `2s`, ...) khi gặp `429` hoặc `5xx`, và ném `APIError` ngay với lỗi `4xx`

## Cài đặt

```bash
cd Week13/lab2
../.venv/bin/pip install --no-build-isolation -e .
```

## Cách dùng

```python
from uetshop_sdk import APIError, UetShopClient

client = UetShopClient(api_key="sk_test_demo", base="http://localhost:5000")
print(client.pricing())
print(client.usage("c1", tier="free"))

try:
    client.usage("c1", tier="unknown")
except APIError as e:
    print(e.status, e.code)
```

## Chạy kiểm thử

```bash
cd Week13/lab2
../.venv/bin/pytest -v tests/
```
