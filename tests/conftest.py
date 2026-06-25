"""\nconftest.py — pytest fixtures shared across all test modules.\n\nEach test function receives a fresh SQLite database (function scope),\nso tests are fully isolated from one another.\n"""
import os
import sys
import sqlite3
import tempfile
import time

import pytest
from werkzeug.security import generate_password_hash

# Make the project root importable regardless of how pytest is invoked
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Core fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def app():
    """
    Flask application configured for testing.

    * TESTING = True (propagates exceptions, disables error catching)
    * Uses a fresh temporary SQLite file — destroyed after each test
    * In-memory cache cleared so no state leaks between tests
    """
    import app as flask_app  # the actual application module

    # ------------------------------------------------------------------
    # Redirect the database to a temporary file
    # ------------------------------------------------------------------
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)  # close the OS fd; sqlite3 will manage its own handle
    original_db = flask_app.DATABASE
    flask_app.DATABASE = db_path

    # ------------------------------------------------------------------
    # Flask test configuration
    # ------------------------------------------------------------------
    flask_app.app.config.update(
        TESTING=True,
        SECRET_KEY="test-secret-key-not-for-production",
        WTF_CSRF_ENABLED=False,
    )

    # ------------------------------------------------------------------
    # Clear the in-memory cache so previous test runs don't interfere
    # ------------------------------------------------------------------
    with flask_app._cache_lock:
        flask_app._cache.clear()

    # ------------------------------------------------------------------
    # Initialise schema on the temp database
    # ------------------------------------------------------------------
    with flask_app.app.app_context():
        flask_app.init_db()

    yield flask_app.app

    # ------------------------------------------------------------------
    # Teardown: restore original DATABASE path and remove temp file.
    # On Windows, SQLite may briefly hold a lock after the last
    # connection closes, so we retry a few times before giving up.
    # ------------------------------------------------------------------
    flask_app.DATABASE = original_db
    for _ in range(8):
        try:
            os.unlink(db_path)
            break
        except PermissionError:
            time.sleep(0.15)


@pytest.fixture()
def client(app):
    """Unauthenticated Flask test client."""
    return app.test_client()


@pytest.fixture()
def auth_client(app, client):
    """
    Test client with a pre-registered and logged-in user.

    The user is inserted directly into the temp DB so we don't rely on
    the registration form logic working correctly here.
    """
    import app as flask_app

    pw_hash = generate_password_hash("TestPass123!")
    with sqlite3.connect(flask_app.DATABASE) as conn:
        conn.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            ("testuser", "testuser@example.com", pw_hash),
        )
        conn.commit()

    resp = client.post(
        "/login",
        data={"username": "testuser", "password": "TestPass123!"},
        follow_redirects=True,
    )
    assert resp.status_code == 200, "auth_client setup: login failed"

    return client
