#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export FLASK_SECRET_KEY="${FLASK_SECRET_KEY:-demo-flask-secret-key-at-least-32-bytes}"
export JWT_SECRET_KEY="${JWT_SECRET_KEY:-demo-jwt-secret-key-at-least-32-bytes!!}"
export DATABASE_URL="sqlite:///lab2_curl_demo.db"
export RATELIMIT_STORAGE_URI="memory://"
export FORCE_HTTPS="false"

PORT="${PORT:-5052}"
BASE_URL="http://127.0.0.1:${PORT}"

rm -f instance/lab2_curl_demo.db lab2_curl_demo.db

.venv/bin/gunicorn -w 1 -b "127.0.0.1:${PORT}" app:app --log-level warning &
SERVER_PID=$!
trap 'kill "$SERVER_PID" 2>/dev/null || true; rm -f instance/lab2_curl_demo.db lab2_curl_demo.db' EXIT

for _ in $(seq 1 20); do
  if curl -sf "${BASE_URL}/healthz" >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

echo "================================================================="
echo "LOP 1 & LOP 2: Secrets tu ENV va Security Headers"
echo "================================================================="
curl -i -s -H "X-Forwarded-Proto: https" "${BASE_URL}/healthz"
echo ""

echo "================================================================="
echo "LOP 4: Goi POST /api/v1/posts KHONG CO TOKEN, ky vong 401"
echo "================================================================="
curl -i -s -X POST "${BASE_URL}/api/v1/posts" \
  -H "Content-Type: application/json" \
  -d '{"title":"Book","content":"Demo"}'
echo ""

echo "================================================================="
echo "LOP 4: Goi POST /api/v1/posts TOKEN SAI, ky vong 401"
echo "================================================================="
curl -i -s -X POST "${BASE_URL}/api/v1/posts" \
  -H "Authorization: Bearer invalid.token.here" \
  -H "Content-Type: application/json" \
  -d '{"title":"Book","content":"Demo"}'
echo ""

echo "================================================================="
echo "DANG NHAP LAY JWT HOP LE va kiem tra Cache-Control"
echo "================================================================="
LOGIN_ALICE=$(curl -s -X POST "${BASE_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@vnu.edu.vn","password":"AlicePass123!"}')
ALICE_TOKEN=$(.venv/bin/python -c 'import json,sys; print(json.loads(sys.stdin.read())["accessToken"])' <<< "$LOGIN_ALICE")

LOGIN_BOB=$(curl -s -X POST "${BASE_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"bob@vnu.edu.vn","password":"BobPass123!"}')
BOB_TOKEN=$(.venv/bin/python -c 'import json,sys; print(json.loads(sys.stdin.read())["accessToken"])' <<< "$LOGIN_BOB")

echo "Da lay token cho Alice va Bob"
curl -i -s -H "Authorization: Bearer ${ALICE_TOKEN}" "${BASE_URL}/api/v1/me"
echo ""

echo "================================================================="
echo "LOP 4: Gui du lieu khong hop le va field la, ky vong 400"
echo "================================================================="
curl -i -s -X POST "${BASE_URL}/api/v1/posts" \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"","content":"test","author_id":999}'
echo ""

echo "================================================================="
echo "LOP 4: Tao bai private, Bob bi chan 403, Alice sua va xoa 200"
echo "================================================================="
CREATE_RESP=$(curl -i -s -X POST "${BASE_URL}/api/v1/posts" \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"Curl Lab 2","content":"Noi dung hop le","visibility":"private"}')
echo "$CREATE_RESP"
echo ""
CREATED_ID=$(printf '%s' "$CREATE_RESP" | tail -n 1 | .venv/bin/python -c 'import json,sys; print(json.loads(sys.stdin.read())["id"])')

echo "--- Bob co doc bai private id=${CREATED_ID}, ky vong 403 ---"
curl -i -s -H "Authorization: Bearer ${BOB_TOKEN}" "${BASE_URL}/api/v1/posts/${CREATED_ID}"
echo ""

echo "--- Alice PATCH bai id=${CREATED_ID}, ky vong 200 ---"
curl -i -s -X PATCH "${BASE_URL}/api/v1/posts/${CREATED_ID}" \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"Curl Lab 2 Updated"}'
echo ""

echo "--- Alice DELETE bai id=${CREATED_ID}, ky vong 200 ---"
curl -i -s -X DELETE "${BASE_URL}/api/v1/posts/${CREATED_ID}" \
  -H "Authorization: Bearer ${ALICE_TOKEN}"
echo ""

echo "================================================================="
echo "LOP 3: Gui POST /api/v1/posts vuot nguong 10/minute, ky vong 429"
echo "================================================================="
for i in $(seq 2 11); do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" -X POST "${BASE_URL}/api/v1/posts" \
    -H "Authorization: Bearer ${ALICE_TOKEN}" \
    -H "Content-Type: application/json" \
    -d "{\"title\":\"Spam ${i}\",\"content\":\"Rate limit test\"}")
  echo "Request ${i}: HTTP ${CODE}"
done

echo "--- Request thu 12 cua Alice, ky vong HTTP 429 ---"
curl -i -s -X POST "${BASE_URL}/api/v1/posts" \
  -H "Authorization: Bearer ${ALICE_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"Over limit","content":"Must be 429"}'
echo ""
