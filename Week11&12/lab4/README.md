# Week 11 - Lab 4: Webhook, Idempotency Key và Retry với Exponential Backoff

Triển khai bài thực hành Webhook thanh toán và kịch bản demo của Buổi 11 & 12:
- `POST /payments` dùng `Idempotency-Key` chống tạo bản ghi thanh toán trùng
- Chữ ký `X-Webhook-Signature` sử dụng HMAC-SHA256 kèm timestamp chống replay
- Retry theo `RETRYABLE_STATUS_CODES` với exponential backoff, jitter và `Retry-After`
- Receiver chống xử lý trùng theo `event_id` duy nhất ngay cả khi lần gửi đầu trả `500` và sender gửi lại

## Chạy kiểm thử và demo trực tiếp

```bash
cd Week11
.venv/bin/pytest lab4/tests/ -v
.venv/bin/python lab4/demo_webhook.py
```
