"""Per-user history: listing, pagination, filtering, privacy, update and delete."""
from bson import ObjectId

from tests.conftest import PAYLOADS


def _make(client, user, endpoint="cold-email", count=1):
    ids = []
    for _ in range(count):
        r = client.post(f"/generate/{endpoint}", json=PAYLOADS[endpoint], headers=user["headers"])
        ids.append(r.json()["record_id"])
    return ids


def test_history_lists_newest_first(client, user):
    first = _make(client, user, "cold-email")[0]
    second = _make(client, user, "linkedin-message")[0]
    page = client.get(f"/history/{user['user_id']}", headers=user["headers"]).json()
    assert page["total"] == 2
    assert [item["record_id"] for item in page["items"]] == [second, first]


def test_pagination_and_filter(client, user):
    _make(client, user, "cold-email", 3)
    _make(client, user, "follow-up", 1)
    url = f"/history/{user['user_id']}"
    page1 = client.get(url, params={"limit": 2, "skip": 0}, headers=user["headers"]).json()
    page2 = client.get(url, params={"limit": 2, "skip": 2}, headers=user["headers"]).json()
    assert len(page1["items"]) == 2 and page1["has_more"] is True
    assert len(page2["items"]) == 2 and page2["has_more"] is False
    filtered = client.get(url, params={"outreach_type": "follow_up"}, headers=user["headers"]).json()
    assert filtered["total"] == 1


def test_get_single_record_includes_inputs(client, user):
    record_id = _make(client, user)[0]
    record = client.get(f"/history/{user['user_id']}/{record_id}", headers=user["headers"]).json()
    assert record["input"]["purpose"].startswith("Ask about backend")


def test_cannot_read_another_users_history(client, user, other_user):
    record_id = _make(client, user)[0]
    # Meera asks for Arjun's list -> 403 Forbidden.
    assert client.get(f"/history/{user['user_id']}", headers=other_user["headers"]).status_code == 403
    # Meera uses HER OWN user id with Arjun's record id -> 404, the record is invisible to her.
    response = client.get(f"/history/{other_user['user_id']}/{record_id}", headers=other_user["headers"])
    assert response.status_code == 404


def test_patch_marks_favourite_and_saves_edit(client, user):
    record_id = _make(client, user)[0]
    url = f"/history/{user['user_id']}/{record_id}"
    updated = client.patch(url, json={"is_favorite": True, "edited_content": "My edited version"},
                           headers=user["headers"]).json()
    assert updated["is_favorite"] is True and updated["edited_content"] == "My edited version"
    favs = client.get(f"/history/{user['user_id']}", params={"favorites_only": True}, headers=user["headers"])
    assert favs.json()["total"] == 1


def test_empty_patch_gives_400(client, user):
    record_id = _make(client, user)[0]
    assert client.patch(f"/history/{user['user_id']}/{record_id}", json={},
                        headers=user["headers"]).status_code == 400


def test_delete_then_404(client, user):
    record_id = _make(client, user)[0]
    url = f"/history/{user['user_id']}/{record_id}"
    assert client.delete(url, headers=user["headers"]).status_code == 204
    assert client.get(url, headers=user["headers"]).status_code == 404
    assert client.delete(url, headers=user["headers"]).status_code == 404


def test_bad_record_ids_give_404(client, user):
    base = f"/history/{user['user_id']}"
    assert client.get(f"{base}/not-an-object-id", headers=user["headers"]).status_code == 404
    assert client.get(f"{base}/{ObjectId()}", headers=user["headers"]).status_code == 404


def test_limit_is_validated(client, user):
    response = client.get(f"/history/{user['user_id']}", params={"limit": 500}, headers=user["headers"])
    assert response.status_code == 422
