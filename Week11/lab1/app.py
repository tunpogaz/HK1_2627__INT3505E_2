from datetime import datetime, timedelta, timezone
import threading
import time
import uuid

from flask import Flask, jsonify, request


def create_app(operation_step_delay: float = 0.05) -> Flask:
    app = Flask(__name__)

    rooms = {
        "42": {"id": "42", "name": "General Room"},
    }
    messages: dict[str, dict] = {}
    users: dict[str, dict] = {
        "7": {
            "id": "7",
            "name": "An",
            "email": "an@example.org",
            "phone": "0901234567",
            "address": "Ha Noi",
            "avatar_color": "blue",
        }
    }
    reports = {
        "r_1": {"id": "r_1", "title": "Monthly Sales"},
    }
    operations: dict[str, dict] = {}
    allowed_user_fields = {"id", "name", "email", "phone", "address", "avatar_color"}

    def _run_operation(op_id: str, result_url: str, should_fail: bool = False) -> None:
        time.sleep(operation_step_delay)
        op = operations.get(op_id)
        if not op:
            return
        op["status"] = "running"
        op["progress"] = 50
        time.sleep(operation_step_delay)
        if should_fail:
            op["status"] = "failed"
            op["error"] = {"code": "EXPORT_FAILED", "message": "Dataset export failed"}
            return
        op["status"] = "succeeded"
        op["progress"] = 100
        op["result"] = {"url": result_url}

    def _start_operation(resource_ref: str, result_url: str, should_fail: bool = False) -> dict:
        op_id = f"op_{uuid.uuid4().hex[:8]}"
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
        op = {
            "id": op_id,
            "resource": resource_ref,
            "status": "queued",
            "progress": 0,
            "expires_at": expires_at,
        }
        operations[op_id] = op
        worker = threading.Thread(
            target=_run_operation,
            args=(op_id, result_url, should_fail),
            daemon=True,
        )
        worker.start()
        return op

    @app.get("/rooms/<room_id>")
    def get_room(room_id: str):
        room = rooms.get(room_id)
        if not room:
            return jsonify({"error": "room not found"}), 404
        return jsonify(room), 200

    @app.get("/rooms/<room_id>/messages")
    def list_room_messages(room_id: str):
        if room_id not in rooms:
            return jsonify({"error": "room not found"}), 404
        room_msgs = [m for m in messages.values() if m["room_id"] == room_id]
        return jsonify({"items": room_msgs}), 200

    @app.post("/rooms/<room_id>/messages")
    def create_room_message(room_id: str):
        if room_id not in rooms:
            return jsonify({"error": "room not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("body"), str) or not body["body"].strip():
            return jsonify({"error": "body is required"}), 400
        msg_id = f"m_{uuid.uuid4().hex[:6]}"
        msg = {
            "id": msg_id,
            "room_id": room_id,
            "body": body["body"].strip(),
            "at": datetime.now(timezone.utc).isoformat(),
        }
        messages[msg_id] = msg
        return jsonify(msg), 201

    @app.delete("/messages/<msg_id>")
    def delete_message(msg_id: str):
        if msg_id not in messages:
            return jsonify({"error": "message not found"}), 404
        del messages[msg_id]
        return jsonify({"deleted": True, "id": msg_id}), 200

    @app.get("/users/<user_id>")
    def get_user(user_id: str):
        user = users.get(user_id)
        if not user:
            return jsonify({"error": "user not found"}), 404
        fields_param = request.args.get("fields", "").strip()
        if not fields_param:
            return jsonify(user), 200
        requested = [f.strip() for f in fields_param.split(",") if f.strip()]
        invalid = [f for f in requested if f not in allowed_user_fields]
        if invalid:
            return jsonify({"error": "invalid fields in mask", "invalid": invalid}), 400
        return jsonify({k: user[k] for k in requested}), 200

    @app.put("/users/<user_id>")
    def replace_user(user_id: str):
        user = users.get(user_id)
        if not user:
            return jsonify({"error": "user not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("name"), str) or not isinstance(body.get("email"), str):
            return jsonify({"error": "PUT requires full representation with name and email"}), 400
        replaced = {
            "id": user_id,
            "name": body["name"].strip(),
            "email": body["email"].strip(),
            "phone": body.get("phone"),
            "address": body.get("address"),
            "avatar_color": body.get("avatar_color"),
        }
        users[user_id] = replaced
        return jsonify(replaced), 200

    @app.patch("/users/<user_id>")
    def patch_user(user_id: str):
        user = users.get(user_id)
        if not user:
            return jsonify({"error": "user not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not body:
            return jsonify({"error": "non-empty JSON object required"}), 400
        immutable_or_unknown = [k for k in body if k not in allowed_user_fields - {"id"}]
        if immutable_or_unknown:
            return jsonify({"error": "invalid patch fields", "fields": immutable_or_unknown}), 400
        for key, value in body.items():
            user[key] = value.strip() if isinstance(value, str) else value
        return jsonify(user), 200

    @app.post("/reports/<report_id>:export")
    def export_report(report_id: str):
        if report_id not in reports:
            return jsonify({"error": "report not found"}), 404
        body = request.get_json(silent=True) or {}
        fmt = body.get("format", "csv")
        if fmt not in {"csv", "pdf"}:
            return jsonify({"error": "unsupported format"}), 400
        op = _start_operation(
            resource_ref=f"/reports/{report_id}",
            result_url=f"https://files.example.org/reports/{report_id}.{fmt}",
            should_fail=bool(body.get("simulate_fail", False)),
        )
        return jsonify(op), 202, {"Location": f"/operations/{op['id']}"}

    @app.post("/exports")
    def create_export():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("dataset"), str):
            return jsonify({"error": "dataset is required"}), 400
        op = _start_operation(
            resource_ref=f"/datasets/{body['dataset']}",
            result_url=f"https://files.example.org/exports/{body['dataset']}.csv",
            should_fail=bool(body.get("simulate_fail", False)),
        )
        return jsonify(op), 202, {"Location": f"/operations/{op['id']}"}

    @app.get("/operations/<op_id>")
    def get_operation(op_id: str):
        op = operations.get(op_id)
        if not op:
            return jsonify({"error": "operation not found"}), 404
        return jsonify(op), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8101, debug=False)
