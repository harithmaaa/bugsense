import csv
import io
import json
import sqlite3

import database
from dbtarget import sqlite_only

SECRET_CODE = 'API_KEY_MARKER = "do-not-leak-me"\npassword = "hunter2hunter2"\n'
ADMIN_URLS = ["/api/admin/overview", "/api/admin/report.csv"]


def scan(client, code=SECRET_CODE, filename="private_name.py"):
    r = client.post("/api/scan", json={"code": code, "filename": filename})
    assert r.status_code == 201
    return r.get_json()


# ---- Who may use the admin routes ----------------------------------------


def test_visitor_gets_401(anon_client):
    for url in ADMIN_URLS:
        assert anon_client.get(url).status_code == 401


def test_normal_user_gets_403(client):
    for url in ADMIN_URLS:
        r = client.get(url)
        assert r.status_code == 403
        assert "error" in r.get_json()


def test_admin_gets_200(admin_client):
    for url in ADMIN_URLS:
        assert admin_client.get(url).status_code == 200


def test_cannot_register_as_admin(app, anon_client):
    r = anon_client.post(
        "/api/auth/register",
        json={"name": "Sneaky", "email": "sneaky@example.com", "password": "password123",
              "is_admin": True, "isAdmin": 1, "role": "admin"},
    )
    assert r.status_code == 201
    assert r.get_json()["user"]["is_admin"] is False
    assert anon_client.get("/api/admin/overview").status_code == 403


def test_me_reports_admin_flag(client, admin_client):
    assert client.get("/api/auth/me").get_json()["user"]["is_admin"] is False
    assert admin_client.get("/api/auth/me").get_json()["user"]["is_admin"] is True


def test_set_admin_unknown_email(app):
    assert database.set_admin(app.config["DATABASE"], "nobody@example.com") is False


def test_admin_can_be_removed(app, admin_client):
    database.set_admin(app.config["DATABASE"], "admin@example.com", False)
    assert admin_client.get("/api/admin/overview").status_code == 403


# ---- What the admin sees -------------------------------------------------


def test_overview_counts_all_users(client, other_client, admin_client):
    scan(client)
    scan(client)
    scan(other_client)
    o = admin_client.get("/api/admin/overview").get_json()
    assert o["total_users"] == 3
    assert o["total_scans"] == 3
    assert o["scans_7d"] == 3
    assert o["new_users_7d"] == 3
    assert sum(o["by_severity"].values()) == o["total_findings"]
    assert o["total_findings"] > 0
    assert len(o["scans_per_day"]) == 14
    assert sum(d["scans"] for d in o["scans_per_day"]) == 3
    counts = {u["email"]: u["scan_count"] for u in o["users"]}
    assert counts["test@example.com"] == 2
    assert counts["other@example.com"] == 1
    assert counts["admin@example.com"] == 0


def test_overview_empty_system(admin_client):
    o = admin_client.get("/api/admin/overview").get_json()
    assert o["total_scans"] == 0
    assert o["avg_findings_per_scan"] == 0
    assert o["top_rules"] == []


def test_overview_never_contains_source_code_or_file_names(client, admin_client):
    scan(client)
    body = admin_client.get("/api/admin/overview").get_data(as_text=True)
    assert "do-not-leak-me" not in body
    assert "hunter2" not in body
    assert "private_name.py" not in body
    assert "source_code" not in body
    assert "password_hash" not in body


def test_report_never_contains_source_code_or_hashes(client, admin_client):
    scan(client)
    body = admin_client.get("/api/admin/report.csv").get_data(as_text=True)
    assert "do-not-leak-me" not in body
    assert "private_name.py" not in body
    assert "pbkdf2" not in body and "scrypt" not in body


def test_admin_still_cannot_open_other_peoples_scans(client, admin_client):
    scan_id = scan(client)["scan_id"]
    assert admin_client.get(f"/api/scans/{scan_id}").status_code == 404
    assert admin_client.delete(f"/api/scans/{scan_id}").status_code == 404
    assert admin_client.get("/api/scans").get_json() == []


def test_user_lines_hold_no_password_data(client, admin_client):
    o = admin_client.get("/api/admin/overview").get_json()
    for u in o["users"]:
        assert set(u) == {"user_id", "name", "email", "created_at", "is_admin", "scan_count", "last_scan"}


# ---- CSV report ----------------------------------------------------------


def test_report_is_a_csv_download(client, admin_client):
    scan(client)
    r = admin_client.get("/api/admin/report.csv")
    assert r.mimetype == "text/csv"
    assert "attachment" in r.headers["Content-Disposition"]
    assert ".csv" in r.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.get_data(as_text=True))))
    flat = [cell for row in rows for cell in row]
    assert "BugSense system report" in flat
    assert "Registered users" in flat
    assert "test@example.com" in flat


def test_report_blocks_spreadsheet_formulas(app, anon_client, admin_client):
    r = anon_client.post(
        "/api/auth/register",
        json={"name": '=HYPERLINK("http://evil.example")', "email": "evil@example.com", "password": "password123"},
    )
    assert r.status_code == 201
    body = admin_client.get("/api/admin/report.csv").get_data(as_text=True)
    assert "\n=HYPERLINK" not in body and ",=HYPERLINK" not in body
    assert "'=HYPERLINK" in body


# ---- Existing databases --------------------------------------------------


@sqlite_only
def test_old_database_without_is_admin_is_upgraded(tmp_path):
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        INSERT INTO users (name, email, password_hash, created_at) VALUES ('Old', 'old@example.com', 'x', '2026-01-01T00:00:00+00:00');
        """
    )
    conn.commit()
    conn.close()
    database.init_db(path)
    assert database.get_user_by_email(path, "old@example.com")["is_admin"] == 0
    assert database.set_admin(path, "old@example.com")
    assert database.get_user_by_email(path, "old@example.com")["is_admin"] == 1