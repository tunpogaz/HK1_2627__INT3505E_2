from flask import Flask, jsonify
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

from analytics import Base, install_analytics


def create_app(db_url: str = "sqlite:///analytics.db") -> Flask:
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    db = scoped_session(sessionmaker(bind=engine))

    app = Flask(__name__)
    install_analytics(app, db)

    @app.teardown_appcontext
    def _cleanup(_exc):
        db.remove()

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.get("/api/v1/pricing")
    def pricing():
        return jsonify(
            {
                "v": "2026-08-31",
                "tiers": {"free": [10_000, 0.50], "pro": [1_000_000, 0.30]},
            }
        )

    return app
