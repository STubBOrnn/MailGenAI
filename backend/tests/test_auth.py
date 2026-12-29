"""Registration, login and protection of endpoints."""
from tests.conftest import register_and_login


def test_register_login_and_me(client):
    session = register_and_login(client)
    me = client.get("/auth/me", headers=session["headers"])
    assert me.status_code == 200
    assert me.json()["email"] == "arjun@example.com"
    assert "password_hash" not in me.json()


def test_password_is_stored_hashed(client, db):
    register_and_login(client)
    stored = db["users"].find_one({"email": "arjun@example.com"})
    assert stored["password_hash"] != "a-long-password-123"
    assert stored["password_hash"].startswith("$argon2")


def test_duplicate_email_is_rejected(client):
    register_and_login(client)
    again = client.post("/auth/register", json={
        "name": "Someone", "email": "ARJUN@example.com", "password": "another-password-1"})
    assert again.status_code == 409


def test_wrong_password_gives_401(client):
    register_and_login(client)
    response = client.post("/auth/login", json={"email": "arjun@example.com", "password": "wrong-password"})
    assert response.status_code == 401


def test_short_password_gives_422(client):
    response = client.post("/auth/register", json={"name": "A", "email": "a@example.com", "password": "short"})
    assert response.status_code == 422


def test_missing_or_bad_token_gives_401(client):
    assert client.get("/auth/me").status_code == 401
    bad = client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert bad.status_code == 401
