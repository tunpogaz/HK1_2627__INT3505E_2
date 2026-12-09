import hashlib
import hmac
import time


def sign_payload(secret: str, raw_body: bytes, timestamp: int | None = None) -> tuple[str, int]:
    ts = int(time.time()) if timestamp is None else timestamp
    signed_content = f"{ts}.".encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    return f"t={ts},v1={digest}", ts


def verify_signature(
    secret: str,
    signature_header: str,
    raw_body: bytes,
    max_age_seconds: int = 300,
    now: int | None = None,
) -> tuple[bool, str]:
    if not signature_header:
        return False, "missing signature header"

    parts = {}
    for segment in signature_header.split(","):
        if "=" in segment:
            k, v = segment.strip().split("=", 1)
            parts[k] = v

    if "t" not in parts or "v1" not in parts:
        return False, "malformed signature header"

    try:
        ts = int(parts["t"])
    except ValueError:
        return False, "invalid timestamp"

    current_ts = int(time.time()) if now is None else now
    if abs(current_ts - ts) > max_age_seconds:
        return False, "signature timestamp expired"

    expected_signed = f"{ts}.".encode("utf-8") + raw_body
    expected_digest = hmac.new(secret.encode("utf-8"), expected_signed, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_digest, parts["v1"]):
        return False, "signature mismatch"

    return True, "ok"
