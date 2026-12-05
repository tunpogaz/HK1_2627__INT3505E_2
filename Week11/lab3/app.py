from datetime import datetime, timezone
import uuid

from flask import Flask, jsonify, request


def create_app() -> Flask:
    app = Flask(__name__)

    users = {
        "u_7": {"id": "u_7", "name": "An", "email": "an@example.org"},
        "u_8": {"id": "u_8", "name": "Binh", "email": "binh@example.org"},
    }
    orders = {
        "o_9": {"id": "o_9", "user": "u_7", "total": 120000},
    }
    groups = {
        "g_3": {"id": "g_3", "name": "Backend Team"},
    }
    memberships: dict[str, dict] = {}
    channels: dict[str, set[str]] = {
        "c_1": set(),
    }
    jobs: dict[str, dict] = {
        "job_5": {
            "id": "job_5",
            "spec": {"type": "report"},
            "schedule": "0 2 * * SUN",
            "state": "enabled",
        }
    }
    executions: dict[str, list[dict]] = {
        "job_5": [],
    }

    @app.get("/orders/<order_id>")
    def get_order(order_id: str):
        order = orders.get(order_id)
        if not order:
            return jsonify({"error": "order not found"}), 404
        embed = request.args.get("embed", "").strip()
        if embed and embed != "user":
            return jsonify({"error": "unsupported embed field"}), 400
        if embed == "user":
            u = users.get(order["user"])
            return jsonify(
                {
                    "id": order["id"],
                    "user": {"id": u["id"], "name": u["name"]} if u else None,
                    "total": order["total"],
                }
            ), 200
        return jsonify(order), 200

    @app.post("/groups/<group_id>/memberships")
    def create_membership(group_id: str):
        if group_id not in groups:
            return jsonify({"error": "group not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": "invalid json payload"}), 400
        user_id = body.get("user")
        role = body.get("role", "member")
        if user_id not in users:
            return jsonify({"error": "user not found"}), 404
        if role not in {"admin", "member"}:
            return jsonify({"error": "invalid role"}), 400
        duplicate = next(
            (m for m in memberships.values() if m["group"] == group_id and m["user"] == user_id),
            None,
        )
        if duplicate:
            return jsonify({"error": "membership already exists"}), 409

        m_id = f"m_{uuid.uuid4().hex[:6]}"
        membership = {
            "id": m_id,
            "group": group_id,
            "user": user_id,
            "role": role,
            "since": datetime.now(timezone.utc).isoformat(),
        }
        memberships[m_id] = membership
        return jsonify(membership), 201

    @app.get("/groups/<group_id>/memberships")
    def list_group_memberships(group_id: str):
        if group_id not in groups:
            return jsonify({"error": "group not found"}), 404
        items = [m for m in memberships.values() if m["group"] == group_id]
        return jsonify({"items": items}), 200

    @app.patch("/memberships/<membership_id>")
    def update_membership(membership_id: str):
        membership = memberships.get(membership_id)
        if not membership:
            return jsonify({"error": "membership not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or body.get("role") not in {"admin", "member"}:
            return jsonify({"error": "valid role is required"}), 400
        membership["role"] = body["role"]
        return jsonify(membership), 200

    @app.delete("/memberships/<membership_id>")
    def delete_membership(membership_id: str):
        if membership_id not in memberships:
            return jsonify({"error": "membership not found"}), 404
        del memberships[membership_id]
        return jsonify({"deleted": True, "id": membership_id}), 200

    @app.post("/channels/<channel_id>/users:add")
    def add_user_to_channel(channel_id: str):
        if channel_id not in channels:
            return jsonify({"error": "channel not found"}), 404
        body = request.get_json(silent=True)
        user_id = body.get("user") if isinstance(body, dict) else None
        if user_id not in users:
            return jsonify({"error": "user not found"}), 404
        channels[channel_id].add(user_id)
        return jsonify({"channel": channel_id, "users": sorted(channels[channel_id])}), 200

    @app.post("/channels/<channel_id>/users:remove")
    def remove_user_from_channel(channel_id: str):
        if channel_id not in channels:
            return jsonify({"error": "channel not found"}), 404
        body = request.get_json(silent=True)
        user_id = body.get("user") if isinstance(body, dict) else None
        if user_id not in users:
            return jsonify({"error": "user not found"}), 404
        channels[channel_id].discard(user_id)
        return jsonify({"channel": channel_id, "users": sorted(channels[channel_id])}), 200

    @app.post("/jobs")
    def create_job():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("spec"), dict):
            return jsonify({"error": "spec object is required"}), 400
        state = body.get("state", "enabled")
        if state not in {"enabled", "disabled"}:
            return jsonify({"error": "invalid state"}), 400
        job_id = f"job_{uuid.uuid4().hex[:6]}"
        job = {
            "id": job_id,
            "spec": body["spec"],
            "schedule": body.get("schedule"),
            "state": state,
        }
        jobs[job_id] = job
        executions[job_id] = []
        return jsonify(job), 201

    @app.get("/jobs/<job_id>")
    def get_job(job_id: str):
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "job not found"}), 404
        return jsonify(job), 200

    @app.patch("/jobs/<job_id>")
    def patch_job(job_id: str):
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "job not found"}), 404
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not body:
            return jsonify({"error": "non-empty JSON object required"}), 400
        if "state" in body:
            if body["state"] not in {"enabled", "disabled"}:
                return jsonify({"error": "invalid state"}), 400
            job["state"] = body["state"]
        if "schedule" in body:
            job["schedule"] = body["schedule"]
        return jsonify(job), 200

    @app.post("/jobs/<job_id>:run")
    def run_job(job_id: str):
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "job not found"}), 404
        if job["state"] != "enabled":
            return jsonify({"error": "job is disabled"}), 409
        execution = {
            "id": f"exec_{uuid.uuid4().hex[:8]}",
            "job_id": job_id,
            "operation_id": f"op_{uuid.uuid4().hex[:8]}",
            "status": "succeeded",
            "triggered_at": datetime.now(timezone.utc).isoformat(),
        }
        executions[job_id].append(execution)
        return jsonify(execution), 202

    @app.get("/jobs/<job_id>/executions")
    def list_job_executions(job_id: str):
        if job_id not in jobs:
            return jsonify({"error": "job not found"}), 404
        return jsonify({"items": executions[job_id]}), 200

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8103, debug=False)
