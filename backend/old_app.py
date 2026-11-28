import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

import database
from analyzer import analyze
from analyzer.rules import ALL_RULES

MAX_BYTES = 1_000_000  # 1 MB is plenty for one source file
DEFAULT_FILENAME = "pasted_code.py"


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["DATABASE"] = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "bugsense.db"
    )
    app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
    app.config["ALLOWED_ORIGIN"] = "http://localhost:5173"
    if test_config:
        app.config.update(test_config)

    database.init_db(app.config["DATABASE"])

    def db():
        return app.config["DATABASE"]

    def error(message, status):
        return jsonify({"error": message}), status

    # Let the React dev server call this API from the browser
    @app.before_request
    def answer_preflight():
        if request.method == "OPTIONS":
            return "", 204

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = app.config["ALLOWED_ORIGIN"]
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
        return response

    # Errors always come back as JSON
    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        if exc.code == 413:
            return error("File is too large. The limit is 1 MB.", 413)
        return error(exc.description, exc.code)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.get("/api/rules")
    def rules():
        return jsonify([{"name": r.name, "severity": r.severity} for r in ALL_RULES])

    def read_request_code():
        """Get the code from a file upload or from JSON.

        Returns (filename, code, None), or (None, None, error_response).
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
                    'Send JSON like {"code": "..."} or upload a file named "file".',
                    400,
                )
            filename = secure_filename(str(data.get("filename") or "")) or DEFAULT_FILENAME
            raw = data["code"].encode("utf-8")

        if len(raw) > MAX_BYTES:
            return None, None, error("File is too large. The limit is 1 MB.", 413)
        try:
            code = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None, None, error("The file must be UTF-8 text.", 400)
        if not code.strip():
            return None, None, error("There is nothing to scan. The code is empty.", 400)
        return filename, code, None

    @app.post("/api/scan")
    def scan():
        filename, code, problem = read_request_code()
        if problem:
            return problem

        result = analyze(code)  # the code is parsed, never run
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
            db(), filename, code, result["findings"]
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
    def scans():
        try:
            limit = min(max(int(request.args.get("limit", 50)), 1), 200)
        except ValueError:
            return error("limit must be a number.", 400)
        return jsonify(database.list_scans(db(), limit))

    @app.get("/api/scans/<int:scan_id>")
    def scan_detail(scan_id):
        found = database.get_scan(db(), scan_id)
        if found is None:
            return error("Scan not found.", 404)
        return jsonify(found)

    @app.delete("/api/scans/<int:scan_id>")
    def scan_delete(scan_id):
        if not database.delete_scan(db(), scan_id):
            return error("Scan not found.", 404)
        return "", 204

    @app.get("/api/stats")
    def stats():
        return jsonify(database.get_stats(db()))

    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=5000)