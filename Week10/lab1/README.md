# Week 10 - Lab 1: Dựng CI/CD Pipeline & Multi-stage Docker Container cho Flask API

Thực hành theo **Slide 7 (Thực hành 4.1)** & **Slide 23 (Bài tập 1 nộp LMS)** - Môn Kiến trúc hướng dịch vụ (SOA): *Buổi 10 - Service Operation: Change Strategy, Security và Monitoring*.

---

## 1. Mục tiêu bài lab

1. **Chuẩn hóa ứng dụng cho môi trường Production**:
   - Flask API phục vụ qua production WSGI server (**Gunicorn**).
   - Tích hợp 2 chuẩn health-check quan trọng của Kubernetes/Cloud Native:
     - `GET /healthz`: Liveness probe (kiểm tra tiến trình còn sống).
     - `GET /readyz`: Readiness probe (kiểm tra service đã sẵn sàng nhận traffic).
2. **Tối ưu hóa Docker Image (Multi-stage build)**:
   - Tách biệt **Build stage** (chứa công cụ build, virtual environment) và **Runtime stage** (chỉ chứa binary thực thi gọn nhẹ dựa trên `python:3.12-slim`).
   - Chạy dưới quyền người dùng không có đặc quyền root (**non-root user** `65532:65532`) để đảm bảo an toàn runtime.
3. **Thiết lập CI/CD Pipeline tự động hóa với GitHub Actions**:
   - **Stage 1 (Test)**: Tự động chạy unit test với `pytest` khi có commit đẩy lên nhánh `main`.
   - **Stage 2 (Publish)**: Đăng nhập GitHub Container Registry (`ghcr.io`), build và gắn nhãn (tag) image bằng **Git commit SHA** (tránh chỉ dùng `latest` để đảm bảo tính bất biến - *immutable artifact*).
   - **Stage 3 (Deploy)**: SSH vào VM Ubuntu, chạy `deploy.sh` với cơ chế kiểm tra readiness và **tự động rollback** nếu phát hiện lỗi.

---

## 2. Cấu trúc thư mục

```text
Week10/lab1/
├── app.py                      # Flask app có /healthz, /readyz và API endpoints
├── Dockerfile                  # Multi-stage Docker build, non-root user
├── .dockerignore               # Bỏ qua venv, cache, tests khi build image
├── requirements.txt            # flask, gunicorn, pytest
├── deploy.sh                   # Script triển khai trên VM có readiness check & rollback
├── tests/
│   ├── __init__.py
│   └── test_app.py             # 5 unit tests kiểm thử healthz, readyz, endpoints
├── .github/workflows/
│   └── ci.yml                  # Pipeline CI/CD (Test -> Publish GHCR -> Deploy SSH)
└── README.md                   # Tài liệu chi tiết
```

---

## 3. Bốn điểm cốt lõi cần nhớ (Từ Slide 7)

1. **Image định danh bằng Git SHA / Digest**:
   - Tuyệt đối không dùng tag `latest` làm căn cứ triển khai production vì `latest` bị ghi đè, không thể truy vết phiên bản code chính xác và gây khó khăn khi cần rollback khẩn cấp.
2. **Gunicorn trong `requirements.txt`**:
   - Không chạy Flask development server (`flask run`) ngoài môi trường thật. Gunicorn quản lý worker tiến trình và xử lý concurrency tin cậy.
3. **Deploy script trên máy chủ**:
   - Máy chủ VM cần quyền pull image từ GHCR (thông qua `docker login ghcr.io`).
4. **Readiness Check và Rollback**:
   - Khi deploy phiên bản mới, bắt buộc phải thăm dò `/healthz` định kỳ trước khi ngắt container cũ. Nếu sau số lần retry quy định mà service không phản hồi `200 OK`, script tự động khôi phục (rollback) lại container phiên bản trước đó.

---

## 4. Hướng dẫn chạy và kiểm thử cục bộ

### 4.1. Chạy Unit Tests tự động bằng Pytest
```bash
source /Users/tuanphong/Downloads/KTHDV/HK1_2627__INT3505E_2/Week7/.venv/bin/activate
cd /Users/tuanphong/Downloads/KTHDV/HK1_2627__INT3505E_2/Week10/lab1
pytest tests/ -v
```

### 4.2. Khởi chạy ứng dụng bằng Gunicorn (Chuẩn Production)
```bash
gunicorn -b 0.0.0.0:8000 app:app
```
Kiểm tra endpoints bằng cURL:
```bash
# Kiểm tra Liveness
curl -i http://127.0.0.1:8000/healthz

# Kiểm tra Readiness
curl -i http://127.0.0.1:8000/readyz

# Kiểm tra Trang chủ
curl -i http://127.0.0.1:8000/
```

### 4.3. Build và chạy thử nghiệm bằng Docker
```bash
# Build image gắn tag git SHA cục bộ
docker build -t flask-api:local-test .

# Khởi chạy container dưới non-root user
docker run -d --name flask-test -p 8000:8000 flask-api:local-test

# Kiểm tra log và trạng thái
docker logs flask-test
curl -i http://localhost:8000/healthz

# Dọn dẹp
docker stop flask-test && docker rm flask-test
```

---

## 5. Hướng dẫn đưa lên GitHub Actions

1. **Tạo GitHub Repository Secret**:
   Để bước Deploy qua SSH hoạt động, tại repo GitHub vào **Settings > Secrets and variables > Actions**:
   - `PROD_HOST`: Địa chỉ IP của máy chủ Ubuntu (ví dụ: `203.0.113.10`).
   - `PROD_USER`: Tên tài khoản SSH (ví dụ: `ubuntu`).
   - `SSH_KEY`: Khóa SSH Private Key dùng để truy cập server.
2. **Kích hoạt Pipeline**:
   - Mỗi khi push code lên nhánh `main`, GitHub Actions sẽ tự động kích hoạt workflow `.github/workflows/week10-lab1-ci.yml`.
   - Các giai đoạn sẽ lần lượt chuyển trạng thái xanh: `test` $\rightarrow$ `publish` $\rightarrow$ `deploy`.
