from datetime import datetime, timedelta, timezone

import database
from app import create_app
from dbtarget import new_target, sqlite_only

GOOD = {"email": "test@example.com", "password": "correct horse"}


def bad(client, email="test@example.com"):
    return client.post("/api/auth/login", json={"email": email, "password": "wrong password"})


def good(client):
    return client.post("/api/auth/login", json=GOOD)


def make_app(tmp_path, **config):
    app = create_app({"TESTING": True, "DATABASE": new_target(tmp_path), **config})
    return app


def signed_up(tmp_path, **config):
    app = make_app(tmp_path, **config)
    c = app.test_client()
    assert c.post("/api/auth/register", json={"name": "T", "password": GOOD["password"], "email": GOOD["email"]}).status_code == 201
    return app, app.test_client()


# ---- Login ----------------------------------------------------------------


def test_five_wrong_passwords_then_blocked(tmp_path):
    _, c = signed_up(tmp_path)
    for _ in range(5):
        assert bad(c).status_code == 401
    r = bad(c)
    assert r.status_code == 429
    assert "Too many attempts" in r.get_json()["error"]
    assert int(r.headers["Retry-After"]) > 0


def test_correct_password_is_blocked_too_while_locked(tmp_path):
    _, c = signed_up(tmp_path)
    for _ in range(5):
        bad(c)
    assert good(c).status_code == 429


def test_four_wrong_then_right_password_works_and_resets(tmp_path):
    _, c = signed_up(tmp_path)
    for _ in range(4):
        bad(c)
    assert good(c).status_code == 200
    for _ in range(4):  # the count started again from zero
        assert bad(c).status_code == 401


def test_block_is_the_same_for_unknown_emails(tmp_path):
    _, c = signed_up(tmp_path)
    for _ in range(5):
        assert bad(c, "nobody@example.com").status_code == 401
    r = bad(c, "nobody@example.com")
    assert r.status_code == 429
    assert r.get_json()["error"].startswith("Too many attempts")


def test_one_email_blocked_does_not_block_another_email(tmp_path):
    app, c = signed_up(tmp_path)
    for _ in range(5):
        bad(c, "a@example.com")
    assert bad(c, "a@example.com").status_code == 429
    assert good(c).status_code == 200


def test_old_failures_stop_counting(tmp_path):
    app, c = signed_up(tmp_path)
    path = app.config["DATABASE"]
    old = (datetime.now(timezone.utc) - timedelta(minutes=16)).isoformat(timespec="seconds")
    for _ in range(5):
        database.record_attempt(path, "login_pair", "test@example.com|127.0.0.1", at=old)
    assert good(c).status_code == 200


def test_block_lifts_after_the_window(tmp_path):
    app, c = signed_up(tmp_path, LOGIN_WINDOW_SECONDS=60)
    path = app.config["DATABASE"]
    old = (datetime.now(timezone.utc) - timedelta(seconds=61)).isoformat(timespec="seconds")
    for _ in range(5):
        database.record_attempt(path, "login_pair", "test@example.com|127.0.0.1", at=old)
    assert bad(c).status_code == 401  # counted from zero again


def test_one_address_cannot_try_many_emails(tmp_path):
    _, c = signed_up(tmp_path, LOGIN_IP_MAX_FAILS=6)
    for i in range(6):
        assert bad(c, f"user{i}@example.com").status_code == 401
    assert bad(c, "another@example.com").status_code == 429
    assert good(c).status_code == 429


def test_different_address_is_not_blocked(tmp_path):
    app, c = signed_up(tmp_path)
    for _ in range(5):
        bad(c)
    assert bad(c).status_code == 429
    other = app.test_client()
    r = other.post(
        "/api/auth/login", json=GOOD, environ_overrides={"REMOTE_ADDR": "203.0.113.9"}
    )
    assert r.status_code == 200


def test_malformed_login_does_not_count(tmp_path):
    _, c = signed_up(tmp_path)
    for _ in range(10):
        assert c.post("/api/auth/login", json={"email": 5}).status_code == 400
    assert good(c).status_code == 200


# ---- Sign-up --------------------------------------------------------------


def test_signup_spam_is_limited(tmp_path):
    app = make_app(tmp_path, REGISTER_MAX=3)
    c = app.test_client()
    for i in range(3):
        r = c.post("/api/auth/register", json={"name": "N", "email": f"n{i}@example.com", "password": "password123"})
        assert r.status_code == 201
    r = c.post("/api/auth/register", json={"name": "N", "email": "n9@example.com", "password": "password123"})
    assert r.status_code == 429
    assert "Retry-After" in r.headers


def test_invalid_signup_forms_do_not_use_up_the_limit(tmp_path):
    app = make_app(tmp_path, REGISTER_MAX=2)
    c = app.test_client()
    for _ in range(5):
        assert c.post("/api/auth/register", json={"name": "N"}).status_code == 400
    assert c.post("/api/auth/register", json={"name": "N", "email": "n@example.com", "password": "password123"}).status_code == 201


# ---- Proxy handling -------------------------------------------------------


def test_forged_forwarded_header_is_ignored_by_default(tmp_path):
    app, c = signed_up(tmp_path)
    for i in range(5):
        c.post("/api/auth/login", json={"email": GOOD["email"], "password": "x" * 9},
               headers={"X-Forwarded-For": f"198.51.100.{i}"})
    r = c.post("/api/auth/login", json={"email": GOOD["email"], "password": "x" * 9},
               headers={"X-Forwarded-For": "198.51.100.99"})
    assert r.status_code == 429  # changing the header did not give a fresh allowance


def test_forwarded_header_used_when_behind_a_proxy(tmp_path):
    app, c = signed_up(tmp_path, PROXY_COUNT=1)
    for _ in range(5):
        c.post("/api/auth/login", json={"email": GOOD["email"], "password": "x" * 9},
               headers={"X-Forwarded-For": "198.51.100.1"})
    blocked = c.post("/api/auth/login", json=GOOD, headers={"X-Forwarded-For": "198.51.100.1"})
    other = c.post("/api/auth/login", json=GOOD, headers={"X-Forwarded-For": "198.51.100.2"})
    assert blocked.status_code == 429
    assert other.status_code == 200


# ---- Old databases --------------------------------------------------------


@sqlite_only
def test_attempts_table_added_to_existing_database(tmp_path):
    import sqlite3

    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE scans (scan_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, filename TEXT,
            scanned_at TEXT, total_findings INTEGER, source_code TEXT);
        """
    )
    conn.commit()
    conn.close()
    database.init_db(path)
    database.record_attempt(path, "login_ip", "1.2.3.4")
    assert len(database.recent_attempts(path, "login_ip", "1.2.3.4", 60)) == 1