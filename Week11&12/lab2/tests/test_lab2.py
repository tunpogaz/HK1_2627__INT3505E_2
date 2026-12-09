import pytest
from app import create_app


@pytest.fixture
def client():
    application = create_app(":memory:")
    application.config["TESTING"] = True
    with application.test_client() as test_client:
        yield test_client


def test_filtering_whitelisted_and_rejects_unknown_columns(client):
    res = client.get("/orders?status=paid&region=ap-southeast&size=10")
    assert res.status_code == 200
    items = res.get_json()["items"]
    assert len(items) == 6
    assert all(i["status"] == "paid" and i["region"] == "ap-southeast" for i in items)

    bad_col = client.get("/orders?internal_secret=123")
    assert bad_col.status_code == 400


def test_cursor_pagination_stable_under_deletes(client):
    p1 = client.get("/orders?status=paid&region=ap-southeast&size=2").get_json()
    assert len(p1["items"]) == 2
    assert p1["has_more"] is True
    assert [i["id"] for i in p1["items"]] == [1, 2]

    first_id = p1["items"][0]["id"]
    assert client.delete(f"/orders/{first_id}").status_code == 200

    p2 = client.get(f"/orders?status=paid&region=ap-southeast&size=2&cursor={p1['next_cursor']}").get_json()
    assert [i["id"] for i in p2["items"]] == [5, 6]
    assert p2["has_more"] is True

    p3 = client.get(f"/orders?status=paid&region=ap-southeast&size=2&cursor={p2['next_cursor']}").get_json()
    assert [i["id"] for i in p3["items"]] == [8, 9]
    assert p3["has_more"] is False
    assert p3["next_cursor"] is None


def test_invalid_cursor_rejected(client):
    assert client.get("/orders?cursor=not-valid-base64").status_code == 400


def test_atomic_batch_delete_rolls_back_on_partial_missing(client):
    res_abort = client.post("/users:batchDelete", json={"ids": ["1", "999"]})
    assert res_abort.status_code == 404
    assert res_abort.get_json()["missing_ids"] == ["999"]

    users_after_abort = client.get("/users").get_json()["items"]
    assert [u["id"] for u in users_after_abort] == ["1", "2", "3", "4"]


def test_atomic_batch_delete_success(client):
    res_ok = client.post("/users:batchDelete", json={"ids": ["1", "3"]})
    assert res_ok.status_code == 200
    assert res_ok.get_json()["count"] == 2

    remaining = client.get("/users").get_json()["items"]
    assert [u["id"] for u in remaining] == ["2", "4"]
