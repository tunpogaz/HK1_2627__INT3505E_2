#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Script triển khai tự động trên VM Ubuntu có cơ chế Readiness Check & Rollback
# Cách dùng: ./deploy.sh <GIT_SHA>
# ==============================================================================

GIT_SHA=${1:-latest}
IMAGE_NAME=${IMAGE_NAME:-"ghcr.io/${GITHUB_REPOSITORY:-phamphong240706/flask-api}"}
TARGET_IMAGE="${IMAGE_NAME}:${GIT_SHA}"
CONTAINER_NAME="flask-api-prod"
BACKUP_CONTAINER="flask-api-backup"
PORT=8000
HEALTHCHECK_URL="http://127.0.0.1:${PORT}/healthz"
MAX_RETRIES=15
RETRY_INTERVAL=2

echo "=========================================================="
echo "Bắt đầu triển khai phiên bản: ${TARGET_IMAGE}"
echo "Thời gian: $(date -u '+%Y-%m-%d %H:%M:%SZ')"
echo "=========================================================="

# 1. Kéo Image mới từ GitHub Container Registry (GHCR)
echo "[1/4] Kéo docker image mới từ registry..."
docker pull "${TARGET_IMAGE}"

# 2. Chuẩn bị container dự phòng (Backup) nếu đang có container cũ chạy
if docker ps -a --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    echo "[2/4] Sao lưu container hiện tại để sẵn sàng rollback nếu cần..."
    docker stop "${BACKUP_CONTAINER}" 2>/dev/null || true
    docker rm "${BACKUP_CONTAINER}" 2>/dev/null || true
    docker rename "${CONTAINER_NAME}" "${BACKUP_CONTAINER}"
fi

# 3. Khởi chạy container mới từ Image vừa kéo
echo "[3/4] Khởi chạy container mới gắn tag git SHA: ${GIT_SHA}..."
docker run -d \
    --name "${CONTAINER_NAME}" \
    --restart unless-stopped \
    -p "${PORT}:8000" \
    -e FLASK_ENV=production \
    -e GIT_SHA="${GIT_SHA}" \
    "${TARGET_IMAGE}"

# 4. Kiểm tra sức khỏe (Health / Readiness Check)
echo "[4/4] Kiểm tra trạng thái service tại ${HEALTHCHECK_URL}..."
SUCCESS=false
for i in $(seq 1 ${MAX_RETRIES}); do
    if curl -s -f "${HEALTHCHECK_URL}" > /dev/null; then
        echo "--> Health check thành công ở lần thử thứ ${i}!"
        SUCCESS=true
        break
    fi
    echo "Đang chờ ứng dụng khởi động (lần ${i}/${MAX_RETRIES})..."
    sleep ${RETRY_INTERVAL}
done

if [ "$SUCCESS" = true ]; then
    echo "=========================================================="
    echo "TRIỂN KHAI THÀNH CÔNG! Phiên bản hiện tại: ${GIT_SHA}"
    echo "=========================================================="
    # Xoá bỏ container backup cũ vì bản mới đã chạy tốt
    docker stop "${BACKUP_CONTAINER}" 2>/dev/null || true
    docker rm "${BACKUP_CONTAINER}" 2>/dev/null || true
    exit 0
else
    echo "=========================================================="
    echo "LỖI: Health check thất bại! Đang tiến hành ROLLBACK về bản cũ..."
    echo "=========================================================="
    docker stop "${CONTAINER_NAME}" || true
    docker rm "${CONTAINER_NAME}" || true
    if docker ps -a --format '{{.Names}}' | grep -q "^${BACKUP_CONTAINER}$"; then
        docker rename "${BACKUP_CONTAINER}" "${CONTAINER_NAME}"
        docker start "${CONTAINER_NAME}"
        echo "--> Đã khôi phục phiên bản trước thành công!"
    else
        echo "--> CẢNH BÁO: Không có container backup nào để khôi phục!"
    fi
    exit 1
fi
