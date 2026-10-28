"""Test harness: a throwaway database and empty libraries, so the app can be
imported and driven through FastAPI's TestClient without touching /cache.

The environment has to be set before anything under app/ is imported — the
modules read their paths at import time.
"""

import os
import sys
import tempfile
from pathlib import Path

_ROOT = Path(tempfile.mkdtemp(prefix="homereel-tests-"))
for _name in ("movies", "series", "anime", "posters", "transcode"):
    (_ROOT / _name).mkdir()
os.environ.update({
    "DB_PATH": str(_ROOT / "library.db"),
    "MOVIES_PATH": str(_ROOT / "movies"),
    "SERIES_PATH": str(_ROOT / "series"),
    "ANIME_PATH": str(_ROOT / "anime"),
    "POSTER_DIR": str(_ROOT / "posters"),
    "TRANSCODE_DIR": str(_ROOT / "transcode"),
    "SCAN_INTERVAL": "0",
})
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest                                    # noqa: E402
from fastapi.testclient import TestClient        # noqa: E402

from app import auth, main                       # noqa: E402
from app.database import get_conn, init_db       # noqa: E402

init_db()

PASSWORD = "correct horse battery"


@pytest.fixture(autouse=True)
def _fresh_throttles():
    """Lockouts are in-process state; one test's failures must not leak into
    the next one's."""
    auth._FAILURES.clear()
    yield


@pytest.fixture
def client():
    # Not used as a context manager on purpose: that would run the startup
    # hook, which scans libraries and rewrites the static HTML in place.
    return TestClient(main.app)


def make_user(username, role="viewer"):
    """An account that has finished 2FA enrolment, so it can hold a session."""
    if auth.get_user(username) is None:
        auth.create_user(username, PASSWORD, role)
        conn = get_conn()
        conn.execute("UPDATE users SET totp_secret = 'JBSWY3DPEHPK3PXP', "
                     "totp_confirmed_at = datetime('now') WHERE username = ?", (username,))
        conn.commit()
        conn.close()
    return username


def signed_in(client, username, role="viewer"):
    make_user(username, role)
    client.cookies.set(auth.SESSION_COOKIE, auth.start_session(username))
    return client
