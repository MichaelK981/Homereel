"""Failed-password throttling and the Quick Connect rate limit."""

from app import auth
from conftest import PASSWORD, make_user, signed_in


def _bad_login(client, username="dave", headers=None):
    return client.post("/api/auth/login", json={"username": username, "password": "wrong"},
                       headers=headers or {})


def test_lockout_after_repeated_failures(lan_client):
    make_user("dave")
    for _ in range(auth.LOCKOUT_AFTER):
        assert _bad_login(lan_client).status_code == 401
    assert _bad_login(lan_client).status_code == 429
    # Even the right password is refused while locked.
    response = lan_client.post("/api/auth/login", json={"username": "dave", "password": PASSWORD})
    assert response.status_code == 429


def test_lockout_grows_with_further_misses():
    for _ in range(auth.LOCKOUT_AFTER):
        auth._record_failure("erin", "198.51.100.1")
    first = auth.is_locked_out("erin", "198.51.100.1")
    for _ in range(3):
        auth._record_failure("erin", "198.51.100.1")
    assert auth.is_locked_out("erin", "198.51.100.1") > first
    for _ in range(50):
        auth._record_failure("erin", "198.51.100.1")
    assert auth.is_locked_out("erin", "198.51.100.1") <= auth.MAX_LOCKOUT_SECONDS


def test_one_address_spraying_many_accounts_is_locked_out():
    for i in range(auth.IP_LOCKOUT_AFTER):
        auth._record_failure(f"user{i}", "198.51.100.2")
    assert auth.is_locked_out("someone-else", "198.51.100.2") > 0
    assert auth.is_locked_out("someone-else", "198.51.100.3") == 0


def test_tunnel_visitors_are_throttled_separately(proxy_client):
    """Behind cloudflared every request shares one socket address; one
    visitor's misses must not lock the account for another."""
    make_user("dave")
    attacker = {"x-forwarded-for": "203.0.113.66", "x-forwarded-proto": "https"}
    for _ in range(auth.LOCKOUT_AFTER + 1):
        _bad_login(proxy_client, headers=attacker)
    assert _bad_login(proxy_client, headers=attacker).status_code == 429
    owner = {"x-forwarded-for": "203.0.113.10", "x-forwarded-proto": "https"}
    response = proxy_client.post("/api/auth/login", headers=owner,
                                 json={"username": "dave", "password": PASSWORD})
    assert response.status_code == 200


def test_password_recheck_inside_a_session_is_throttled(lan_client):
    signed_in(lan_client, "frank")
    for _ in range(auth.LOCKOUT_AFTER):
        response = lan_client.post("/api/auth/password",
                                   json={"current_password": "guess", "new_password": "x" * 12})
        assert response.status_code == 403
    for path, body in (("/api/auth/password", {"current_password": PASSWORD, "new_password": "y" * 12}),
                       ("/api/auth/2fa/new", {"password": PASSWORD}),
                       ("/api/auth/2fa/backup-codes", {"password": PASSWORD})):
        assert lan_client.post(path, json=body).status_code == 429, path


def test_quick_connect_start_is_rate_limited(lan_client):
    for _ in range(10):
        assert lan_client.post("/api/auth/quickconnect/start").status_code == 200
    assert lan_client.post("/api/auth/quickconnect/start").status_code == 429
