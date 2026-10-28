"""TRUSTED_PROXIES: forwarded headers count only from the proxy itself."""

from app import auth
from conftest import PASSWORD, make_user

HTTPS = {"x-forwarded-proto": "https", "x-forwarded-for": "203.0.113.7"}


def _login(client, headers=None):
    make_user("carol")
    return client.post("/api/auth/login", json={"username": "carol", "password": PASSWORD},
                       headers=headers or {})


def _cookie_header(response, name):
    return next(h for h in response.headers.get_list("set-cookie") if h.startswith(name + "="))


def test_cookie_is_secure_when_the_tunnel_says_https(proxy_client):
    response = _login(proxy_client, HTTPS)
    assert "secure" in _cookie_header(response, auth.PENDING_COOKIE).lower()


def test_cookie_is_not_secure_on_plain_lan_http(lan_client):
    response = _login(lan_client)
    assert "secure" not in _cookie_header(response, auth.PENDING_COOKIE).lower()


def test_lan_client_cannot_claim_https(lan_client):
    response = _login(lan_client, HTTPS)
    assert "secure" not in _cookie_header(response, auth.PENDING_COOKIE).lower()


def test_cloudflare_visitor_header_is_understood(proxy_client):
    response = _login(proxy_client, {"cf-visitor": '{"scheme":"https"}'})
    assert "secure" in _cookie_header(response, auth.PENDING_COOKIE).lower()


def test_forwarded_for_is_believed_only_from_the_proxy():
    from starlette.requests import Request
    from app import main

    def request_from(host):
        return Request({"type": "http", "client": (host, 1), "path": "/",
                        "headers": [(b"x-forwarded-for", b"203.0.113.7")]})

    assert main._client_host(request_from("10.9.9.9")) == "203.0.113.7"
    assert main._client_host(request_from("192.168.18.50")) == "192.168.18.50"
