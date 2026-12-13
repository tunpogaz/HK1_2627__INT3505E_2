# TaxCheck VN API

API kiểm tra hợp lệ mã số thuế Việt Nam theo chuẩn modulo-11 và định dạng ký hiệu hóa đơn điện tử theo Thông tư 78/2021/TT-BTC.

## Cài đặt và chạy

```bash
cd Week13/homework
../.venv/bin/pip install -r requirements.txt
export FLASK_APP=app.py
../.venv/bin/flask run --port 5000
```

## Ví dụ curl

Tạo lượt kiểm tra mới:

```bash
curl -i -X POST http://localhost:5000/api/v1/verifications \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sk_test_demo" \
  -d '{"tax_id":"0100112437","invoice_serial":"1C25TAA","invoice_number":"00012345","amount_vnd":15000000}'
```

Expected response, status `201`, kèm header `X-RateLimit-Remaining`:

```json
{
  "id": "ver_8f2a1c90b1",
  "tax_id": "0100112437",
  "is_valid": true,
  "status": "valid",
  "entity_type": "enterprise",
  "province_code": "01",
  "province_name": "Ha Noi",
  "checksum_expected": 7,
  "reason": "ok",
  "invoice_serial": "1C25TAA",
  "invoice_number": "00012345",
  "invoice_valid": true,
  "amount_vnd": 15000000,
  "created_at": "2026-12-13T16:20:00Z"
}
```

Lấy danh sách, chi tiết theo ID và metrics hệ thống:

```bash
curl -H "X-API-Key: sk_test_demo" "http://localhost:5000/api/v1/verifications?status=valid"
curl -H "X-API-Key: sk_test_demo" http://localhost:5000/api/v1/verifications/ver_8f2a1c90b1
curl -H "X-API-Key: sk_test_demo" http://localhost:5000/api/v1/admin/metrics
```

Expected response cho `/api/v1/admin/metrics`:

```json
{"today_calls": 3, "api_mau_30d": 1, "error_rate_pct": 0.0, "avg_latency_ms": 2.41}
```

## Chạy kiểm thử

```bash
cd Week13/homework
../.venv/bin/pytest -v tests/
```
