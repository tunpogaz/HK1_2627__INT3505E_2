# Week 10 - Lab 2: Bảo vệ Flask API với 4 lớp Security Production

Kế thừa API Auth + CRUD từ Buổi 6 và bổ sung 4 lớp bảo vệ production:
1. **Secrets Management & 12-Factor Hardening**
2. **HTTPS & Security Headers với Flask-Talisman**
3. **Rate Limiting với Flask-Limiter**
4. **JWT Authentication, Scope/BOLA Authorization và Input Validation với Marshmallow**

---

## 1. Cấu trúc thư mục

- `app.py`: Flask API hoàn chỉnh Auth, CRUD và 4 lớp bảo vệ
- `auth.py`: JWT callbacks, RBAC/Scope decorators, BOLA policy và RFC 7807 errors
- `models.py`: SQLAlchemy models gồm User, Post, Friendship và bcrypt hashing
- `schemas.py`: Marshmallow schemas chống Mass Assignment và kiểm tra đầu vào
- `requirements.txt`: Danh sách thư viện phụ thuộc
- `.env.example`: Mẫu biến môi trường
- `.gitignore`: Bỏ qua `.venv`, `.env`, `instance/`, `*.db`
- `verify_curl.sh`: Script chạy Gunicorn và curl chứng minh 4 lớp bảo vệ
- `tests/test_security.py`: 9 pytest tests cho cả 4 lớp bảo vệ
- `README.md`: Tài liệu hướng dẫn

---

## 2. Chi tiết 4 lớp bảo vệ

1. **Lớp 1 — Secrets từ Environment & Hardening**
   - `FLASK_SECRET_KEY` và `JWT_SECRET_KEY` bắt buộc nạp từ `os.environ`; ứng dụng từ chối khởi chạy nếu thiếu.
   - Tắt `DEBUG=False`, `PROPAGATE_EXCEPTIONS=False`, giới hạn `MAX_CONTENT_LENGTH=1MB`.
   - Các error handler `400`, `401`, `403`, `404`, `405`, `413`, `429`, `500` trả JSON chuẩn RFC 7807, không làm lộ stack trace.

2. **Lớp 2 — Security Headers**
   - `Flask-Talisman` tự động gắn `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'`, `Referrer-Policy`.
   - Gắn `Strict-Transport-Security: max-age=31536000; includeSubDomains` khi chạy qua HTTPS hoặc `X-Forwarded-Proto: https`.
   - Endpoint `/api/v1/auth/*` và `/api/v1/me` luôn gắn `Cache-Control: no-store`.

3. **Lớp 3 — Rate Limiting**
   - Hàm `client_key` giải mã và xác thực chữ ký, `sub`, `exp` của JWT để giới hạn theo `u:<user_id>` nếu đã xác thực hợp lệ, ngược lại giới hạn theo IP.
   - `POST /api/v1/auth/login` giới hạn `5/minute;20/hour` theo IP chống brute-force.
   - `POST /api/v1/posts` giới hạn `10/minute` theo user hoặc IP.
   - Bật `headers_enabled=True` trả về `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After` và mã `HTTP 429` khi vượt ngưỡng.

4. **Lớp 4 — JWT + RBAC/Scope + BOLA + Input Validation**
   - Thứ tự decorator chuẩn: `@app.<method>` đến `@limiter.limit`, `@jwt_required()`, `@require_scopes(...)` rồi đến handler.
   - Đầy đủ CRUD trên `/api/v1/posts` gồm `GET`, `POST`, `PATCH`, `DELETE` với object-level BOLA check.
   - `Marshmallow` dùng `unknown=RAISE` chặn Mass Assignment và kiểm tra chặt kiểu dữ liệu, độ dài.

---

## 3. Hướng dẫn chạy và kiểm chứng

### 3.1. Chạy bộ test tự động
```bash
cd "Week10/lab 2"
.venv/bin/pytest tests/ -v
```

### 3.2. Chạy server bằng Gunicorn
```bash
cd "Week10/lab 2"
export FLASK_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export JWT_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
.venv/bin/gunicorn -w 1 -b 127.0.0.1:5000 app:app
```

### 3.3. Chạy `curl` tự động chứng minh 4 lớp bảo vệ
```bash
cd "Week10/lab 2"
./verify_curl.sh
```
Script tự bật Gunicorn tạm thời và kiểm tra lần lượt:
- Security Headers gồm Talisman, HSTS và `Cache-Control: no-store`
- JWT thiếu hoặc sai token trả về `401 Unauthorized`
- Input validation và Mass assignment trả về `400 Bad Request`
- CRUD và BOLA cross-user trả về `201 Created`, `403 Forbidden`, `200 OK`
- Rate limit vượt 10 request mỗi phút trả về `429 Too Many Requests` kèm `Retry-After`
