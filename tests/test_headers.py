"""Security headers, HSTS and the http:// -> https:// redirect."""

from app import main


def test_security_headers_on_a_public_page(lan_client):
    response = lan_client.get("/login")
    for header, value in main.SECURITY_HEADERS.items():
        assert response.headers[header] == value


def test_security_headers_on_a_401_too(lan_client):
    response = lan_client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_no_hsts_on_plain_lan_http(lan_client):
    assert "strict-transport-security" not in lan_client.get("/login").headers


def test_hsts_when_the_tunnel_says_https(proxy_client):
    response = proxy_client.get("/login", headers={"x-forwarded-proto": "https"})
    assert response.headers["strict-transport-security"].startswith("max-age=")


def test_http_through_the_tunnel_is_redirected_to_https(proxy_client):
    response = proxy_client.get("/login?next=x", follow_redirects=False,
                                headers={"x-forwarded-proto": "http",
                                         "host": "homereel.example.com"})
    assert response.status_code == 308
    assert response.headers["location"] == "https://homereel.example.com/login?next=x"
    assert response.headers["cache-control"] == "no-store"


def test_lan_http_is_never_redirected(lan_client):
    response = lan_client.get("/login", follow_redirects=False,
                              headers={"x-forwarded-proto": "http"})
    assert response.status_code == 200
