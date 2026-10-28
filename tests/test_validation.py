"""Input limits: oversized fields and bodies, bad numbers, bad byte ranges."""

from app import main
from app.database import get_conn
from conftest import signed_in


def test_huge_password_is_refused_before_hashing(client):
    response = client.post("/api/auth/login", json={"username": "a", "password": "x" * 10_000})
    assert response.status_code == 422


def test_oversized_body_is_refused(client):
    response = client.post("/api/auth/login", content=b"{" + b" " * (main.MAX_BODY_BYTES + 1) + b"}",
                           headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_overlong_search_query_is_refused(client):
    signed_in(client, "gina")
    assert client.get("/api/search", params={"q": "x" * 201}).status_code == 422


def test_progress_rejects_nan_and_negative_positions(client):
    signed_in(client, "gina")
    for position in (-5, "NaN", "Infinity"):
        response = client.post("/api/progress", json={"item_id": 1, "position": position})
        assert response.status_code == 422, position


def test_new_user_fields_are_capped(client):
    signed_in(client, "admin1", role="admin")
    response = client.post("/api/users", json={"username": "u" * 65, "password": "x" * 12})
    assert response.status_code == 422
    response = client.post("/api/users", json={"username": "u", "password": "x" * 257})
    assert response.status_code == 422


def _movie(tmp_path_factory):
    folder = tmp_path_factory.mktemp("media")
    path = folder / "Film (2020).mp4"
    path.write_bytes(b"0123456789")
    conn = get_conn()
    cur = conn.execute("INSERT INTO items (library, type, title, path) VALUES "
                       "('movies', 'movie', 'Film', ?)", (str(path),))
    conn.commit()
    conn.close()
    return cur.lastrowid


def _profile_id(username):
    conn = get_conn()
    row = conn.execute("SELECT id FROM profiles WHERE username = ?", (username,)).fetchone()
    conn.close()
    return row["id"]


def test_unsatisfiable_range_gets_416(client, tmp_path_factory):
    item_id = _movie(tmp_path_factory)
    signed_in(client, "admin1", role="admin")
    client.cookies.set("mms_profile", str(_profile_id("admin1")))
    response = client.get(f"/stream/{item_id}", headers={"range": "bytes=50-"})
    assert response.status_code == 416
    assert response.headers["content-range"] == "bytes */10"
    response = client.get(f"/stream/{item_id}", headers={"range": "bytes=2-5"})
    assert response.status_code == 206 and response.content == b"2345"


def test_transcode_failure_does_not_leak_the_ffmpeg_log(client, tmp_path_factory, monkeypatch):
    from app import transcoder
    item_id = _movie(tmp_path_factory)
    signed_in(client, "admin1", role="admin")
    client.cookies.set("mms_profile", str(_profile_id("admin1")))
    monkeypatch.setattr(transcoder, "start_transcode", lambda *a: tmp_path_factory.mktemp("t"))
    monkeypatch.setattr(transcoder, "wait_for_playlist", lambda work_dir: False)
    monkeypatch.setattr(transcoder, "get_last_log_lines",
                        lambda work_dir: "Error opening /secret/server/path/Film.mkv")
    monkeypatch.setattr(transcoder, "probe_duration", lambda path: 100)
    response = client.get(f"/transcode/{item_id}/1080p/0/0/playlist.m3u8")
    assert response.status_code == 503
    assert "/secret/server/path" not in response.text
