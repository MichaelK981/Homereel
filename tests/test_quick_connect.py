"""Quick Connect: no raw session token at rest, single-use pickup."""

from app import auth
from app.database import get_conn
from conftest import signed_in


def test_pairing_hands_over_one_working_session(client):
    pairing = client.post("/api/auth/quickconnect/start").json()
    assert client.get(f"/api/auth/quickconnect/poll/{pairing['token']}").json() == {"status": "pending"}

    phone = signed_in(client, "hank")
    assert phone.post("/api/auth/quickconnect/approve", json={"token": pairing["token"]}).status_code == 200

    conn = get_conn()
    stored = conn.execute("SELECT session_token FROM quick_connect").fetchall()
    conn.close()
    assert all(row["session_token"] is None for row in stored)

    first = client.get(f"/api/auth/quickconnect/poll/{pairing['token']}").json()
    assert first["status"] == "approved" and first["username"] == "hank"
    assert auth.session_user(first["session_token"])["username"] == "hank"

    second = client.get(f"/api/auth/quickconnect/poll/{pairing['token']}").json()
    assert second == {"status": "expired"}


def test_a_pairing_cannot_be_approved_twice(client):
    pairing = client.post("/api/auth/quickconnect/start").json()
    phone = signed_in(client, "hank")
    assert phone.post("/api/auth/quickconnect/approve", json={"token": pairing["token"]}).status_code == 200
    assert phone.post("/api/auth/quickconnect/approve", json={"token": pairing["token"]}).status_code == 404


def test_approve_needs_a_session(client):
    pairing = client.post("/api/auth/quickconnect/start").json()
    response = client.post("/api/auth/quickconnect/approve", json={"token": pairing["token"]})
    assert response.status_code == 401
