"""Things that behave differently in MySQL than in SQLite, checked on whichever database is in use."""

from contextlib import closing

import database


def test_a_one_megabyte_upload_is_stored_in_full(client):
    code = "# " + ("a" * 900_000) + "é" * 5_000 + "\nx = 1\n"  # far over the 64 KB a plain MySQL TEXT holds
    assert len(code.encode("utf-8")) > 900_000
    r = client.post("/api/scan", json={"code": code, "filename": "big.py"})
    assert r.status_code == 201
    got = client.get(f"/api/scans/{r.get_json()['scan_id']}").get_json()
    assert got["source_code"] == code


def test_emoji_and_non_latin_text_round_trip(client):
    code = 'name = "Ayşe 🐞 学生"\n# 変数\n'
    sid = client.post("/api/scan", json={"code": code, "filename": "ünï.py"}).get_json()["scan_id"]
    assert client.get(f"/api/scans/{sid}").get_json()["source_code"] == code


def test_user_names_with_emoji_and_quotes(anon_client):
    r = anon_client.post(
        "/api/auth/register",
        json={"name": "O'Brien \"Bug\" 🐞; DROP TABLE users;--", "email": "q@example.com", "password": "password123"},
    )
    assert r.status_code == 201
    assert anon_client.get("/api/auth/me").get_json()["user"]["name"] == "O'Brien \"Bug\" 🐞; DROP TABLE users;--"


def test_sql_in_a_value_is_stored_as_text(anon_client, app):
    anon_client.post("/api/auth/register", json={"name": "x", "email": "a@example.com", "password": "password123"})
    bad = anon_client.post("/api/auth/login", json={"email": "a@example.com' OR '1'='1", "password": "x" * 9})
    assert bad.status_code == 401
    assert database.get_user_by_email(app.config["DATABASE"], "a@example.com") is not None


def test_percent_signs_in_values_are_safe(client):
    code = 'fmt = "%s %d 100%"\n'  # % is special to the MySQL driver, so it must be handled
    sid = client.post("/api/scan", json={"code": code, "filename": "p%s.py"}).get_json()["scan_id"]
    assert client.get(f"/api/scans/{sid}").get_json()["source_code"] == code


def test_duplicate_email_is_a_409_on_both_databases(anon_client):
    body = {"name": "x", "email": "dup@example.com", "password": "password123"}
    assert anon_client.post("/api/auth/register", json=body).status_code == 201
    assert anon_client.post("/api/auth/register", json=body).status_code == 409


def test_the_rows_come_back_as_plain_dicts(app, client):
    with closing(database.connect(app.config["DATABASE"])) as conn:
        row = conn.execute("SELECT user_id, email FROM users").fetchone()
    assert row["email"] == "test@example.com"


def test_mysql_address_parsing_handles_special_characters(monkeypatch):
    if database.pymysql is None:
        return
    seen = {}

    def fake_connect(**kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop here")

    monkeypatch.setattr(database.pymysql, "connect", fake_connect)
    try:
        database.connect("mysql://me%40x:p%40ss%2Fw%3Ard@db.example.com:3307/mydb?ssl=false")
    except RuntimeError:
        pass
    assert seen["user"] == "me@x" and seen["password"] == "p@ss/w:rd"
    assert seen["host"] == "db.example.com" and seen["port"] == 3307 and seen["database"] == "mydb"
    assert "ssl" not in seen


def test_tls_is_checked_when_asked_for(monkeypatch):
    if database.pymysql is None:
        return
    seen = {}

    def fake_connect(**kwargs):
        seen.update(kwargs)
        raise RuntimeError("stop here")

    monkeypatch.setattr(database.pymysql, "connect", fake_connect)
    try:
        database.connect("mysql://u:p@db.example.com/mydb?ssl=true")
    except RuntimeError:
        pass
    import ssl

    ctx = seen["ssl"]
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True