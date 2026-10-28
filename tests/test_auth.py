"""Baseline access control: what is gated, and on what."""

from app import auth
from conftest import PASSWORD, make_user, signed_in


def test_api_requires_a_session(client):
    assert client.get("/api/auth/me").status_code == 401


def test_page_without_session_redirects_to_login(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_login_page_is_public(client):
    assert client.get("/login").status_code == 200


def test_admin_routes_refuse_a_viewer(client):
    signed_in(client, "viewer1")
    assert client.get("/api/users").status_code == 403
    assert client.post("/api/users", json={"username": "x", "password": "y" * 8}).status_code == 403


def test_admin_can_list_users_without_hashes(client):
    signed_in(client, "admin1", role="admin")
    users = client.get("/api/users").json()
    assert users and all("password_hash" not in u and "totp_secret" not in u for u in users)


def test_wrong_password_is_rejected(client):
    make_user("alice")
    response = client.post("/api/auth/login", json={"username": "alice", "password": "nope"})
    assert response.status_code == 401


def test_right_password_only_buys_a_pending_login(client):
    make_user("alice")
    response = client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["next"] == "totp"
    assert auth.PENDING_COOKIE in response.cookies
    assert auth.SESSION_COOKIE not in response.cookies


def test_role_cannot_be_invented(client):
    signed_in(client, "admin1", role="admin")
    response = client.post("/api/users", json={"username": "mallory", "password": "x" * 10,
                                               "role": "superuser"})
    assert response.status_code == 400
