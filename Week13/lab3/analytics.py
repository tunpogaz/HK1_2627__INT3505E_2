from datetime import datetime, timedelta, timezone
import time

from flask import g, request
from sqlalchemy import Column, DateTime, Float, Integer, String, func
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ApiEvent(Base):
    __tablename__ = "api_events"

    id = Column(Integer, primary_key=True)
    customer_id = Column(String(64), index=True, nullable=False)
    endpoint = Column(String(128), index=True, nullable=False)
    status = Column(Integer, index=True, nullable=False)
    latency_ms = Column(Float, nullable=False)
    created_at = Column(DateTime, default=_utc_now, index=True, nullable=False)


def install_analytics(app, db):
    @app.before_request
    def _t0():
        g.t0 = time.perf_counter()

    @app.after_request
    def _log(response):
        if request.path.startswith(("/admin", "/api/v1/admin", "/health")):
            return response
        t0 = getattr(g, "t0", None)
        latency_ms = (time.perf_counter() - t0) * 1000 if t0 is not None else 0.0
        db.add(
            ApiEvent(
                customer_id=request.headers.get("X-Customer-Id", "anon"),
                endpoint=request.endpoint or "?",
                status=response.status_code,
                latency_ms=latency_ms,
            )
        )
        # shortcut: synchronous commit per request; push to Celery/RQ before >1k req/s
        db.commit()
        return response

    @app.get("/api/v1/admin/metrics")
    def _metrics():
        now = _utc_now()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        cutoff_30d = now - timedelta(days=30)

        today = (
            db.query(func.count(ApiEvent.id))
            .filter(ApiEvent.created_at >= start_of_day)
            .scalar()
            or 0
        )
        mau = (
            db.query(func.count(func.distinct(ApiEvent.customer_id)))
            .filter(ApiEvent.created_at >= cutoff_30d)
            .scalar()
            or 0
        )
        return {"today_calls": today, "api_mau_30d": mau}
