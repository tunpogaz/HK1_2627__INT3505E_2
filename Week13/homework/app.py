import uuid

from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from store import Verification, init_db, install_analytics
from tax_verifier import verify_payload

DEFAULT_API_KEYS = {
    "sk_test_demo": "cust_demo",
    "sk_live_acme": "cust_acme",
}


def _error_response(code: str, message: str, status: int):
    return jsonify({"error": {"code": code, "message": message}}), status


def _rate_limit_key() -> str:
    return request.headers.get("X-API-Key") or get_remote_address()


def create_app(
    db_url: str = "sqlite:///verifications.db",
    api_keys: dict[str, str] | None = None,
    rate_limit: str = "60 per minute",
) -> Flask:
    keys = api_keys if api_keys is not None else DEFAULT_API_KEYS
    db, _engine = init_db(db_url)
    app = Flask(__name__)

    admin_metrics = install_analytics(app, db)

    @app.teardown_appcontext
    def _cleanup(_exc):
        db.remove()

    @app.before_request
    def _authenticate():
        if not request.path.startswith("/api/v1/"):
            return None
        api_key = request.headers.get("X-API-Key", "")
        customer_id = keys.get(api_key)
        if not customer_id:
            return _error_response(
                "unauthorized",
                "Missing or invalid X-API-Key header.",
                401,
            )
        g.customer_id = customer_id
        return None

    # shortcut: in-memory limiter storage; switch to Redis in multi-worker production
    limiter = Limiter(
        key_func=_rate_limit_key,
        app=app,
        storage_uri="memory://",
        default_limits=[rate_limit],
        headers_enabled=True,
    )

    @app.errorhandler(429)
    def _rate_limited(_exc):
        return _error_response(
            "rate_limit_exceeded",
            "API rate limit exceeded. Slow down or upgrade your tier.",
            429,
        )

    @app.get("/health")
    @limiter.exempt
    def health():
        return jsonify({"status": "ok"})

    @app.get("/api/v1/admin/metrics")
    @limiter.exempt
    def get_admin_metrics():
        return jsonify(admin_metrics())

    @app.post("/api/v1/verifications")
    def create_verification():
        try:
            verdict = verify_payload(request.get_json(silent=True))
        except ValueError as exc:
            return _error_response("validation_error", str(exc), 400)

        record = Verification(
            id=f"ver_{uuid.uuid4().hex[:10]}",
            customer_id=g.customer_id,
            **verdict,
        )
        db.add(record)
        db.commit()
        return jsonify(record.to_dict()), 201

    @app.get("/api/v1/verifications")
    def list_verifications():
        status = request.args.get("status")
        if status is not None and status not in ("valid", "invalid"):
            return _error_response("validation_error", "status must be valid or invalid.", 400)

        query = db.query(Verification).filter(Verification.customer_id == g.customer_id)
        if status is not None:
            query = query.filter(Verification.status == status)

        total = query.count()
        rows = query.order_by(Verification.created_at.desc()).limit(50).all()
        return jsonify({"items": [r.to_dict() for r in rows], "total": total})

    @app.get("/api/v1/verifications/<vid>")
    def get_verification(vid: str):
        row = (
            db.query(Verification)
            .filter(Verification.id == vid, Verification.customer_id == g.customer_id)
            .first()
        )
        if row is None:
            return _error_response("not_found", "Verification not found.", 404)
        return jsonify(row.to_dict())

    return app
