import pytest
from app import create_app


@pytest.fixture
def client():
    application = create_app()
    application.config["TESTING"] = True
    with application.test_client() as test_client:
        yield test_client


def test_cross_reference_and_selective_embedding(client):
    ref = client.get("/orders/o_9")
    assert ref.status_code == 200
    assert ref.get_json() == {"id": "o_9", "user": "u_7", "total": 120000}

    embedded = client.get("/orders/o_9?embed=user")
    assert embedded.status_code == 200
    assert embedded.get_json() == {
        "id": "o_9",
        "user": {"id": "u_7", "name": "An"},
        "total": 120000,
    }

    assert client.get("/orders/o_9?embed=secret").status_code == 400


def test_association_resource_memberships_lifecycle(client):
    created = client.post("/groups/g_3/memberships", json={"user": "u_7", "role": "admin"})
    assert created.status_code == 201
    m_id = created.get_json()["id"]

    assert client.post("/groups/g_3/memberships", json={"user": "u_7", "role": "member"}).status_code == 409

    patched = client.patch(f"/memberships/{m_id}", json={"role": "member"})
    assert patched.status_code == 200
    assert patched.get_json()["role"] == "member"
    assert patched.get_json()["id"] == m_id

    listed = client.get("/groups/g_3/memberships").get_json()["items"]
    assert len(listed) == 1

    assert client.delete(f"/memberships/{m_id}").status_code == 200
    assert client.get("/groups/g_3/memberships").get_json()["items"] == []


def test_add_remove_custom_methods(client):
    r1 = client.post("/channels/c_1/users:add", json={"user": "u_7"})
    assert r1.status_code == 200
    assert r1.get_json()["users"] == ["u_7"]

    r2 = client.post("/channels/c_1/users:add", json={"user": "u_8"})
    assert r2.status_code == 200
    assert r2.get_json()["users"] == ["u_7", "u_8"]

    r3 = client.post("/channels/c_1/users:remove", json={"user": "u_7"})
    assert r3.status_code == 200
    assert r3.get_json()["users"] == ["u_8"]


def test_rerunnable_jobs_and_executions(client):
    run1 = client.post("/jobs/job_5:run")
    assert run1.status_code == 202
    run2 = client.post("/jobs/job_5:run")
    assert run2.status_code == 202
    assert run1.get_json()["id"] != run2.get_json()["id"]

    execs = client.get("/jobs/job_5/executions").get_json()["items"]
    assert len(execs) == 2

    assert client.patch("/jobs/job_5", json={"state": "disabled"}).status_code == 200
    assert client.post("/jobs/job_5:run").status_code == 409
