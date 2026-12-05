import time
import pytest
from app import create_app


@pytest.fixture
def client():
    application = create_app(operation_step_delay=0.02)
    application.config["TESTING"] = True
    with application.test_client() as test_client:
        yield test_client


def test_chat_room_crud_and_idempotent_delete(client):
    assert client.get("/rooms/42").status_code == 200

    created = client.post("/rooms/42/messages", json={"body": "xin chao"})
    assert created.status_code == 201
    msg_id = created.get_json()["id"]

    listed = client.get("/rooms/42/messages")
    assert listed.status_code == 200
    assert any(m["id"] == msg_id for m in listed.get_json()["items"])

    first_delete = client.delete(f"/messages/{msg_id}")
    assert first_delete.status_code == 200
    second_delete = client.delete(f"/messages/{msg_id}")
    assert second_delete.status_code == 404


def test_field_mask_partial_retrieval(client):
    full = client.get("/users/7")
    assert full.status_code == 200
    assert set(full.get_json().keys()) == {"id", "name", "email", "phone", "address", "avatar_color"}

    masked = client.get("/users/7?fields=name,email")
    assert masked.status_code == 200
    assert masked.get_json() == {"name": "An", "email": "an@example.org"}

    bad_mask = client.get("/users/7?fields=name,secret_field")
    assert bad_mask.status_code == 400


def test_patch_preserves_unmodified_fields_while_put_replaces(client):
    patched = client.patch("/users/7", json={"avatar_color": "green"})
    assert patched.status_code == 200
    body = patched.get_json()
    assert body["avatar_color"] == "green"
    assert body["name"] == "An"
    assert body["phone"] == "0901234567"

    replaced = client.put("/users/7", json={"name": "An", "email": "new@example.org"})
    assert replaced.status_code == 200
    rep_body = replaced.get_json()
    assert rep_body["email"] == "new@example.org"
    assert rep_body["phone"] is None
    assert rep_body["avatar_color"] is None


def test_custom_method_and_long_running_operation(client):
    res = client.post("/reports/r_1:export", json={"format": "pdf"})
    assert res.status_code == 202
    op_id = res.get_json()["id"]
    assert res.headers["Location"] == f"/operations/{op_id}"

    final_state = None
    for _ in range(20):
        poll = client.get(f"/operations/{op_id}")
        assert poll.status_code == 200
        final_state = poll.get_json()
        if final_state["status"] == "succeeded":
            break
        time.sleep(0.02)

    assert final_state is not None
    assert final_state["status"] == "succeeded"
    assert final_state["result"]["url"].endswith("r_1.pdf")


def test_long_running_operation_failure_state(client):
    res = client.post("/exports", json={"dataset": "orders", "simulate_fail": True})
    assert res.status_code == 202
    op_id = res.get_json()["id"]

    final_state = None
    for _ in range(20):
        poll = client.get(f"/operations/{op_id}")
        final_state = poll.get_json()
        if final_state["status"] == "failed":
            break
        time.sleep(0.02)

    assert final_state is not None
    assert final_state["status"] == "failed"
    assert final_state["error"]["code"] == "EXPORT_FAILED"
