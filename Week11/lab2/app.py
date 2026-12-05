import base64
import json
import sqlite3

from flask import Flask, jsonify, request


def _encode_cursor(last_id: int) -> str:
    raw = json.dumps({"id": last_id}).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _decode_cursor(token: str) -> int | None:
    try:
        data = json.loads(base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8"))
        val = data.get("id")
        if isinstance(val, int) and val >= 0:
            return val
    except Exception:
        return None
    return None


def _init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            status TEXT NOT NULL,
            region TEXT NOT NULL,
            total INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        """
    )
    existing_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    if existing_orders == 0:
        seed_orders = [
            ("paid", "ap-southeast", 100),
            ("paid", "ap-southeast", 200),
            ("pending", "ap-southeast", 150),
            ("paid", "us-east", 300),
            ("paid", "ap-southeast", 400),
            ("paid", "ap-southeast", 500),
            ("cancelled", "eu-west", 250),
            ("paid", "ap-southeast", 600),
            ("paid", "ap-southeast", 700),
        ]
        conn.executemany(
            "INSERT INTO orders (status, region, total) VALUES (?, ?, ?)",
            seed_orders,
        )
    existing_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing_users == 0:
        seed_users = [
            ("1", "An"),
            ("2", "Binh"),
            ("3", "Chi"),
            ("4", "Dung"),
        ]
        conn.executemany("INSERT INTO users (id, name) VALUES (?, ?)", seed_users)
    conn.commit()


def create_app(db_path: str = ":memory:") -> Flask:
    app = Flask(__name__)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _init_db(conn)
    app.db_conn = conn

    allowed_query_params = {"status", "region", "cursor", "size"}
    allowed_statuses = {"paid", "pending", "cancelled"}
    allowed_regions = {"ap-southeast", "us-east", "eu-west"}

    @app.get("/orders")
    def list_orders():
        unknown_params = [k for k in request.args.keys() if k not in allowed_query_params]
        if unknown_params:
            return jsonify({"error": "unsupported filter parameters", "fields": unknown_params}), 400

        status_filter = request.args.get("status")
        if status_filter is not None and status_filter not in allowed_statuses:
            return jsonify({"error": "invalid status filter"}), 400

        region_filter = request.args.get("region")
        if region_filter is not None and region_filter not in allowed_regions:
            return jsonify({"error": "invalid region filter"}), 400

        size_raw = request.args.get("size", "3")
        try:
            size = int(size_raw)
        except ValueError:
            return jsonify({"error": "size must be integer"}), 400
        if not (1 <= size <= 50):
            return jsonify({"error": "size must be between 1 and 50"}), 400

        cursor_token = request.args.get("cursor")
        after_id = 0
        if cursor_token is not None:
            decoded = _decode_cursor(cursor_token)
            if decoded is None:
                return jsonify({"error": "invalid cursor"}), 400
            after_id = decoded

        clauses = ["id > ?"]
        params: list = [after_id]
        if status_filter is not None:
            clauses.append("status = ?")
            params.append(status_filter)
        if region_filter is not None:
            clauses.append("region = ?")
            params.append(region_filter)

        where_sql = " AND ".join(clauses)
        params.append(size + 1)

        rows = conn.execute(
            f"SELECT id, status, region, total FROM orders WHERE {where_sql} ORDER BY id ASC LIMIT ?",
            params,
        ).fetchall()

        has_more = len(rows) > size
        page_rows = rows[:size]
        items = [dict(r) for r in page_rows]
        next_cursor = _encode_cursor(page_rows[-1]["id"]) if has_more and page_rows else None

        return jsonify({"items": items, "next_cursor": next_cursor, "has_more": has_more}), 200

    @app.delete("/orders/<int:order_id>")
    def delete_order(order_id: int):
        cur = conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
        conn.commit()
        if cur.rowcount == 0:
            return jsonify({"error": "order not found"}), 404
        return jsonify({"deleted": True, "id": order_id}), 200

    @app.get("/users")
    def list_users():
        rows = conn.execute("SELECT id, name FROM users ORDER BY id ASC").fetchall()
        return jsonify({"items": [dict(r) for r in rows]}), 200

    @app.post("/users:batchDelete")
    def batch_delete_users():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("ids"), list) or not body["ids"]:
            return jsonify({"error": "non-empty ids list required"}), 400

        ids = body["ids"]
        if len(ids) > 50 or not all(isinstance(i, str) and i.strip() for i in ids):
            return jsonify({"error": "ids must be 1..50 non-empty strings"}), 400
        if len(set(ids)) != len(ids):
            return jsonify({"error": "duplicate ids are not allowed"}), 400

        placeholders = ",".join("?" for _ in ids)
        try:
            conn.execute("BEGIN")
            found_rows = conn.execute(
                f"SELECT id FROM users WHERE id IN ({placeholders})",
                ids,
            ).fetchall()
            found_ids = {r["id"] for r in found_rows}
            missing = [i for i in ids if i not in found_ids]
            if missing:
                conn.rollback()
                return jsonify({"error": "batch aborted, some users not found", "missing_ids": missing}), 404

            conn.execute(f"DELETE FROM users WHERE id IN ({placeholders})", ids)
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            return jsonify({"error": "batch delete failed"}), 500

        return jsonify({"deleted_ids": ids, "count": len(ids)}), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8102, debug=False)
