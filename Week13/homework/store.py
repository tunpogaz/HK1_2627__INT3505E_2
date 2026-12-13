from datetime import datetime, timedelta, timezone
import time

from flask import g, request
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, create_engine, func
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker

Base = declarative_base()


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Verification(Base):
    __tablename__ = "verifications"

    id = Column(String(32), primary_key=True)
    customer_id = Column(String(64), index=True, nullable=False)
    tax_id = Column(String(16), index=True, nullable=False)
    is_valid = Column(Boolean, index=True, nullable=False)
    status = Column(String(16), index=True, nullable=False)
    entity_type = Column(String(16), nullable=False)
    province_code = Column(String(4), nullable=False)
    province_name = Column(String(64), nullable=False)
    checksum_expected = Column(Integer, nullable=True)
    reason = Column(String(64), nullable=False)
    invoice_serial = Column(String(16), nullable=True)
    invoice_number = Column(String(16), nullable=True)
    invoice_valid = Column(Boolean, nullable=True)
    amount_vnd = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utc_now, index=True, nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "tax_id": self.tax_id,
            "is_valid": self.is_valid,
            "status": self.status,
            "entity_type": self.entity_type,
            "province_code": self.province_code,
            "province_name": self.province_name,
            "checksum_expected": self.checksum_expected,
            "reason": self.reason,
            "invoice_serial": self.invoice_serial,
            "invoice_number": self.invoice_number,
            "invoice_valid": self.invoice_valid,
            "amount_vnd": self.amount_vnd,
            "created_at": self.created_at.isoformat() + "Z",
        }


class ApiEvent(Base):
    __tablename__ = "api_events"

    id = Column(Integer, primary_key=True)
    customer_id = Column(String(64), index=True, nullable=False)
    endpoint = Column(String(128), index=True, nullable=False)
    status = Column(Integer, index=True, nullable=False)
    latency_ms = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utc_now, index=True, nullable=False)


def install_analytics(app, db):
    @app.before_request
    def _t0():
        g.t0 = time.perf_counter()

    @app.after_request
    def _log_event(response):
        if request.path.startswith(("/admin", "/api/v1/admin", "/health")):
            return response
        t0 = getattr(g, "t0", None)
        latency_ms = (time.perf_counter() - t0) * 1000 if t0 is not None else 0.0
        customer_id = getattr(g, "customer_id", None) or "anon"
        db.add(
            ApiEvent(
                customer_id=customer_id,
                endpoint=request.endpoint or "?",
                status=response.status_code,
                latency_ms=latency_ms,
            )
        )
        # shortcut: synchronous commit per request; push to async queue before >1k req/s
        db.commit()
        return response

    def admin_metrics():
        now = utc_now()
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        cutoff_30d = now - timedelta(days=30)

        today_calls = (
            db.query(func.count(ApiEvent.id))
            .filter(ApiEvent.created_at >= start_of_day)
            .scalar()
            or 0
        )
        mau_30d = (
            db.query(func.count(func.distinct(ApiEvent.customer_id)))
            .filter(ApiEvent.created_at >= cutoff_30d)
            .scalar()
            or 0
        )
        error_calls = (
            db.query(func.count(ApiEvent.id))
            .filter(ApiEvent.created_at >= start_of_day, ApiEvent.status >= 400)
            .scalar()
            or 0
        )
        avg_latency = (
            db.query(func.avg(ApiEvent.latency_ms))
            .filter(ApiEvent.created_at >= start_of_day)
            .scalar()
            or 0.0
        )
        error_rate_pct = round(error_calls / today_calls * 100, 2) if today_calls else 0.0
        return {
            "today_calls": today_calls,
            "api_mau_30d": mau_30d,
            "error_rate_pct": error_rate_pct,
            "avg_latency_ms": round(avg_latency, 2),
        }

    return admin_metrics


def init_db(db_url: str):
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    return scoped_session(sessionmaker(bind=engine)), engine
