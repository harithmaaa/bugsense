"""Tests for accounts, login sessions and keeping each user's scans private."""

from contextlib import closing

import database

import pytest

from conftest import USER_A, USER_B

CODE = 'password = "abc"\n'


def scan(client, code=CODE, filename="mine.py"):
    return client.post("/api/scan", json={"code": code, "filename": filename})


# ---- Registering ----------------------------------------------------------


def test_register_creates_account_and_logs_in(anon_client):
    response = anon_client.post("/api/auth/register", json=USER_A)
    assert response.status_code == 201
    user = response.get_json()["user"]
    assert user["email"] == "test@example.com"
    assert set(user) == {"user_id", "name", "email", "is_admin"}  # no password data comes back
    assert anon_client.get("/api/auth/me").get_json()["user"]["name"] == "Test User"


def test_email_is_stored_in_lower_case_and_trimmed(anon_client):
    body = {**USER_A, "email": "  Test@Example.COM "}
    assert anon_client.post("/api/auth/register", json=body).get_json()["user"]["email"] == (
        "test@example.com"
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"email": "not-an-email"},
        {"email": "a@b"},
        {"password": "short"},
        {"password": "x" * 200},
        {"name": "   "},
        {"name": "n" * 61},
        {"password": 12345678},
    ],
)
def test_register_rejects_bad_input(anon_client, bad):
    response = anon_client.post("/api/auth/register", json={**USER_A, **bad})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_register_rejects_missing_or_wrong_body(anon_client):
    assert anon_client.post("/api/auth/register").status_code == 400
    assert anon_client.post("/api/auth/register", json={"email": "a@b.co"}).status_code == 400


def test_duplicate_email_is_rejected_even_with_different_case(anon_client, app):
    assert anon_client.post("/api/auth/register", json=USER_A).status_code == 201
    again = app.test_client().post(
        "/api/auth/register", json={**USER_A, "email": "TEST@example.com"}
    )
    assert again.status_code == 409


def test_password_is_stored_hashed_never_as_plain_text(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    with closing(database.connect(app.config["DATABASE"])) as conn:
        row = conn.execute("SELECT password_hash FROM users").fetchone()
    assert USER_A["password"] not in row["password_hash"]
    assert row["password_hash"].startswith(("scrypt:", "pbkdf2:"))


# ---- Logging in and out ---------------------------------------------------


def test_login_with_correct_password(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    fresh = app.test_client()
    response = fresh.post("/api/auth/login", json=USER_A)
    assert response.status_code == 200
    assert fresh.get("/api/auth/me").status_code == 200


def test_wrong_password_and_unknown_email_give_the_same_answer(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    wrong = app.test_client().post(
        "/api/auth/login", json={"email": USER_A["email"], "password": "wrong password"}
    )
    unknown = app.test_client().post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "wrong password"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.get_json() == unknown.get_json()


def test_login_rejects_missing_fields(anon_client):
    assert anon_client.post("/api/auth/login").status_code == 400
    assert anon_client.post("/api/auth/login", json={"email": "a@b.co"}).status_code == 400


def test_session_cookie_is_http_only_and_same_site(anon_client):
    response = anon_client.post("/api/auth/register", json=USER_A)
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_logout_ends_the_session_and_the_old_cookie_stops_working(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    token = anon_client.get_cookie("bugsense_session").value
    assert anon_client.post("/api/auth/logout").status_code == 204
    assert anon_client.get("/api/auth/me").status_code == 401

    stolen = app.test_client()
    stolen.set_cookie("bugsense_session", token)
    assert stolen.get("/api/auth/me").status_code == 401


def test_the_database_keeps_only_a_hash_of_the_session_token(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    token = anon_client.get_cookie("bugsense_session").value
    with closing(database.connect(app.config["DATABASE"])) as conn:
        stored = conn.execute("SELECT token_hash FROM sessions").fetchone()["token_hash"]
    assert stored != token


def test_expired_session_is_rejected(anon_client, app):
    anon_client.post("/api/auth/register", json=USER_A)
    with closing(database.connect(app.config["DATABASE"])) as conn:
        conn.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
        conn.commit()
    assert anon_client.get("/api/auth/me").status_code == 401


def test_made_up_cookie_is_rejected(anon_client):
    anon_client.set_cookie("bugsense_session", "not-a-real-token")
    assert anon_client.get("/api/auth/me").status_code == 401


# ---- Who may call what ----------------------------------------------------


def test_scan_routes_need_login(anon_client):
    assert anon_client.post("/api/scan", json={"code": "x = 1\n"}).status_code == 401
    assert anon_client.get("/api/scans").status_code == 401
    assert anon_client.get("/api/scans/1").status_code == 401
    assert anon_client.delete("/api/scans/1").status_code == 401
    assert anon_client.get("/api/stats").status_code == 401
    assert anon_client.get("/api/auth/me").status_code == 401


def test_health_and_rules_stay_public(anon_client):
    assert anon_client.get("/api/health").status_code == 200
    assert anon_client.get("/api/rules").status_code == 200


# ---- Each user only sees their own scans ----------------------------------


def test_users_cannot_see_each_others_history(client, other_client):
    scan(client)
    assert len(client.get("/api/scans").get_json()) == 1
    assert other_client.get("/api/scans").get_json() == []


def test_user_cannot_open_someone_elses_scan(client, other_client):
    scan_id = scan(client).get_json()["scan_id"]
    assert client.get(f"/api/scans/{scan_id}").status_code == 200
    response = other_client.get(f"/api/scans/{scan_id}")
    assert response.status_code == 404  # looks the same as a scan that does not exist
    assert "password" not in response.get_data(as_text=True)


def test_user_cannot_delete_someone_elses_scan(client, other_client):
    scan_id = scan(client).get_json()["scan_id"]
    assert other_client.delete(f"/api/scans/{scan_id}").status_code == 404
    assert client.get(f"/api/scans/{scan_id}").status_code == 200  # still there


def test_stats_only_count_your_own_scans(client, other_client):
    scan(client)
    scan(client, "x = eval(y)\n")
    scan(other_client)
    mine = client.get("/api/stats").get_json()
    theirs = other_client.get("/api/stats").get_json()
    assert mine["total_scans"] == 2 and mine["total_findings"] == 2
    assert theirs["total_scans"] == 1 and theirs["total_findings"] == 1
    assert mine["by_rule"].get("dangerous-call") == 1
    assert "dangerous-call" not in theirs["by_rule"]


def test_scan_detail_does_not_expose_the_owner_id(client):
    scan_id = scan(client).get_json()["scan_id"]
    assert "user_id" not in client.get(f"/api/scans/{scan_id}").get_json()