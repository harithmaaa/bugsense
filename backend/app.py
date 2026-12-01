"""BugSense backend: a small Flask REST API that returns JSON.

Run it with:  python app.py
The React frontend talks to these endpoints:

    GET    /api/health
    GET    /api/rules
    POST   /api/auth/register  JSON {"name", "email", "password"}
    POST   /api/auth/login     JSON {"email", "password"}
    POST   /api/auth/logout
    GET    /api/auth/me
    POST   /api/scan           (login required) JSON {"code", "filename"} or a file upload
    GET    /api/scans          (login required) only your own scans
    GET    /api/scans/<id>     (login required)
    DELETE /api/scans/<id>     (login required)
    GET    /api/stats          (login required)
    GET    /api/admin/overview (admin only) totals for all users, never source code
    GET    /api/admin/report.csv (admin only) the same totals as a CSV download

Logging in sets a session cookie that JavaScript cannot read (HttpOnly).
"""

import csv
import hashlib
import io
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Flask, Response, g, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import database
from analyzer import analyze
from analyzer.rules import ALL_RULES

MAX_UPLOAD_BYTES = 1_000_000  # 1 MB is plenty for one source file
DEFAULT_FILENAME = "pasted_code.py"

SESSION_COOKIE = "bugsense_session"
SESSION_DAYS = 7
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8
MAX_PASSWORD = 128

# Checked when an email is unknown, so a wrong email and a wrong password take
# about the same time and cannot be told apart.
DUMMY_HASH = generate_password_hash("not-a-real-password")


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE=os.path.join(os.path.dirname(os.path.abspath(__file__)), "bugsense.db"),
        MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
        # Address of the React dev server (Vite uses 5173 by default).
        ALLOWED_ORIGIN=os.environ.get("ALLOWED_ORIGIN", "http://localhost:5173"),
        # Set COOKIE_SECURE=1 when the site is served over HTTPS.
        COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
    )
    if test_config:
        app.config.update(test_config)

    database.init_db(app.config["DATABASE"])

    def db():
        return app.config["DATABASE"]

    def error(message, status):
        return jsonify({"error": message}), status

    # ---- Login sessions -------------------------------------------------
    def hash_token(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def start_session(user_id, response):
        """Create a session and attach its cookie. The database keeps only a hash."""
        token = secrets.token_urlsafe(32)
        expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
        database.create_session(
            db(), hash_token(token), user_id, expires.isoformat(timespec="seconds")
        )
        response.set_cookie(
            SESSION_COOKIE,
            token,
            max_age=SESSION_DAYS * 24 * 3600,
            httponly=True,  # JavaScript cannot read it
            samesite="Lax",  # not sent on cross-site POST or DELETE requests
            secure=app.config["COOKIE_SECURE"],
        )
        return response

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            token = request.cookies.get(SESSION_COOKIE)
            user = database.get_session_user(db(), hash_token(token)) if token else None
            if user is None:
                return error("Please log in to continue.", 401)
            g.user = user
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        """Logged in AND an admin. A normal user gets 403, a visitor gets 401."""

        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not g.user["is_admin"]:
                return error("Admin access is required.", 403)
            return view(*args, **kwargs)

        return wrapped

    # ---- CORS: let the React dev server call this API -------------------
    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = app.config["ALLOWED_ORIGIN"]
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        return response

    @app.before_request
    def answer_preflight():
        # Browsers send an OPTIONS request first when React calls the API.
        if request.method == "OPTIONS":
            return "", 204

    # ---- Errors always come back as JSON --------------------------------
    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        if exc.code == 413:
            return error("File is too large. The limit is 1 MB.", 413)
        return error(exc.description, exc.code)

    # ---- Routes ---------------------------------------------------------
    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.get("/api/rules")
    def rules():
        return jsonify([{"name": r.name, "severity": r.severity} for r in ALL_RULES])

    # ---- Accounts -------------------------------------------------------
    def public_user(user):
        return {
            "user_id": user["user_id"],
            "name": user["name"],
            "email": user["email"],
            "is_admin": bool(user.get("is_admin", 0)),
        }

    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error("Send JSON with name, email and password.", 400)
        name = data.get("name")
        email = data.get("email")
        password = data.get("password")
        if not all(isinstance(v, str) for v in (name, email, password)):
            return error("Name, email and password are all required.", 400)

        name = name.strip()
        email = email.strip().lower()
        if not 1 <= len(name) <= 60:
            return error("Enter your name (up to 60 characters).", 400)
        if len(email) > 254 or not EMAIL_PATTERN.match(email):
            return error("Enter a valid email address.", 400)
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            return error(f"The password must be {MIN_PASSWORD} to {MAX_PASSWORD} characters.", 400)

        user_id = database.create_user(db(), name, email, generate_password_hash(password))
        if user_id is None:
            return error("An account with that email already exists.", 409)
        response = jsonify({"user": {"user_id": user_id, "name": name, "email": email, "is_admin": False}})
        response.status_code = 201
        return start_session(user_id, response)

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error("Send JSON with email and password.", 400)
        email = data.get("email")
        password = data.get("password")
        if not isinstance(email, str) or not isinstance(password, str):
            return error("Email and password are required.", 400)

        user = database.get_user_by_email(db(), email.strip().lower())
        hash_to_check = user["password_hash"] if user else DUMMY_HASH
        password_ok = check_password_hash(hash_to_check, password)
        if user is None or not password_ok:
            return error("Incorrect email or password.", 401)
        return start_session(user["user_id"], jsonify({"user": public_user(user)}))

    @app.post("/api/auth/logout")
    def logout():
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            database.delete_session(db(), hash_token(token))
        response = app.response_class(status=204)
        response.delete_cookie(SESSION_COOKIE)
        return response

    @app.get("/api/auth/me")
    @login_required
    def me():
        return jsonify({"user": public_user(g.user)})

    def read_request_code():
        """Get (filename, code) from a file upload or a JSON body.

        Returns (filename, code, None) or (None, None, error_response).
        """
        if "file" in request.files:
            upload = request.files["file"]
            filename = secure_filename(upload.filename or "") or DEFAULT_FILENAME
            if not filename.lower().endswith(".py"):
                return None, None, error("Only .py files can be scanned.", 400)
            raw = upload.read()
        else:
            data = request.get_json(silent=True)
            if not isinstance(data, dict) or not isinstance(data.get("code"), str):
                return None, None, error(
                    'Send JSON like {"code": "..."} or upload a file named "file".', 400
                )
            filename = secure_filename(str(data.get("filename") or "")) or DEFAULT_FILENAME
            raw = data["code"].encode("utf-8")

        if len(raw) > MAX_UPLOAD_BYTES:
            return None, None, error("File is too large. The limit is 1 MB.", 413)
        try:
            code = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None, None, error("The file must be UTF-8 text.", 400)
        if not code.strip():
            return None, None, error("There is nothing to scan. The code is empty.", 400)
        return filename, code, None

    @app.post("/api/scan")
    @login_required
    def scan():
        filename, code, err = read_request_code()
        if err:
            return err

        result = analyze(code)  # parses only, the code is never run
        if not result["ok"]:
            return (
                jsonify(
                    {
                        "error": "The code has a syntax error, so it cannot be scanned.",
                        "syntax_error": result["error"],
                    }
                ),
                422,
            )

        scan_id, scanned_at = database.save_scan(
            db(), g.user["user_id"], filename, code, result["findings"]
        )
        return (
            jsonify(
                {
                    "scan_id": scan_id,
                    "filename": filename,
                    "scanned_at": scanned_at,
                    "findings": result["findings"],
                    "summary": result["summary"],
                }
            ),
            201,
        )

    @app.get("/api/scans")
    @login_required
    def scans():
        try:
            limit = min(max(int(request.args.get("limit", 50)), 1), 200)
        except ValueError:
            return error("limit must be a number.", 400)
        return jsonify(database.list_scans(db(), g.user["user_id"], limit))

    @app.get("/api/scans/<int:scan_id>")
    @login_required
    def scan_detail(scan_id):
        # Someone else's scan looks exactly like a scan that does not exist.
        found = database.get_scan(db(), g.user["user_id"], scan_id)
        if found is None:
            return error("Scan not found.", 404)
        return jsonify(found)

    @app.delete("/api/scans/<int:scan_id>")
    @login_required
    def scan_delete(scan_id):
        if not database.delete_scan(db(), g.user["user_id"], scan_id):
            return error("Scan not found.", 404)
        return "", 204

    @app.get("/api/stats")
    @login_required
    def stats():
        return jsonify(database.get_stats(db(), g.user["user_id"]))

    # ---- Admin: totals only ---------------------------------------------
    def csv_safe(value):
        """Stop a name like =HYPERLINK(...) from running as a formula in Excel."""
        text = "" if value is None else str(value)
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

    @app.get("/api/admin/overview")
    @admin_required
    def admin_overview():
        return jsonify(database.get_admin_overview(db()))

    @app.get("/api/admin/report.csv")
    @admin_required
    def admin_report():
        o = database.get_admin_overview(db())
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["BugSense system report"])
        w.writerow(["Generated (UTC)", o["generated_at"]])
        w.writerow([])
        w.writerow(["Summary", "Value"])
        for label, key in [
            ("Registered users", "total_users"),
            ("New users (last 7 days)", "new_users_7d"),
            ("Total scans", "total_scans"),
            ("Scans (last 7 days)", "scans_7d"),
            ("Total findings", "total_findings"),
            ("Average findings per scan", "avg_findings_per_scan"),
        ]:
            w.writerow([label, o[key]])
        w.writerow([])
        w.writerow(["Findings by severity", "Count"])
        for level in ("High", "Medium", "Low"):
            w.writerow([level, o["by_severity"][level]])
        w.writerow([])
        w.writerow(["Most common rules", "Count"])
        for item in o["top_rules"]:
            w.writerow([csv_safe(item["rule"]), item["count"]])
        w.writerow([])
        w.writerow(["Date", "Scans"])
        for item in o["scans_per_day"]:
            w.writerow([item["date"], item["scans"]])
        w.writerow([])
        w.writerow(["User", "Email", "Joined", "Scans", "Last scan"])
        for u in o["users"]:
            w.writerow(
                [csv_safe(u["name"]), csv_safe(u["email"]), u["created_at"], u["scan_count"], u["last_scan"] or ""]
            )
        stamp = o["generated_at"][:10]
        return Response(
            out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="bugsense-report-{stamp}.csv"'},
        )

    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=5000)