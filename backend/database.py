"""SQLite storage for users, sessions, scans and findings (standard library only)."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL
);

-- Only a hash of the session token is stored, never the token itself.
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scans (
    scan_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    filename       TEXT    NOT NULL,
    scanned_at     TEXT    NOT NULL,
    total_findings INTEGER NOT NULL,
    source_code    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id     INTEGER NOT NULL REFERENCES scans(scan_id) ON DELETE CASCADE,
    line_number INTEGER NOT NULL,
    rule_name   TEXT    NOT NULL,
    severity    TEXT    NOT NULL,
    message     TEXT    NOT NULL,
    suggestion  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_findings_scan ON findings(scan_id);
CREATE INDEX IF NOT EXISTS idx_scans_user ON scans(user_id);
"""


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db(db_path):
    with closing(connect(db_path)) as conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(scans)")]
        if columns and "user_id" not in columns:
            raise RuntimeError(
                "bugsense.db was created by an older version that had no user accounts. "
                "Stop the server, delete the file bugsense.db, and start it again."
            )
        conn.executescript(SCHEMA)
        conn.commit()


# ---- Users and sessions ---------------------------------------------------


def create_user(db_path, name, email, password_hash):
    """Create an account. Returns the new user_id, or None if the email is taken."""
    with closing(connect(db_path)) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, password_hash, _now()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return None
        return cur.lastrowid


def get_user_by_email(db_path, email):
    with closing(connect(db_path)) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def create_session(db_path, token_hash, user_id, expires_at):
    with closing(connect(db_path)) as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (_now(),))  # tidy up
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, user_id, expires_at),
        )
        conn.commit()


def get_session_user(db_path, token_hash):
    """The user for a valid, unexpired session token hash, or None."""
    with closing(connect(db_path)) as conn:
        row = conn.execute(
            "SELECT users.user_id, users.name, users.email FROM sessions "
            "JOIN users ON users.user_id = sessions.user_id "
            "WHERE sessions.token_hash = ? AND sessions.expires_at > ?",
            (token_hash, _now()),
        ).fetchone()
    return dict(row) if row else None


def delete_session(db_path, token_hash):
    with closing(connect(db_path)) as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()


def save_scan(db_path, user_id, filename, source_code, findings):
    """Save one scan and its findings for a user. Returns (scan_id, scanned_at)."""
    scanned_at = _now()
    with closing(connect(db_path)) as conn:
        cur = conn.execute(
            "INSERT INTO scans (user_id, filename, scanned_at, total_findings, source_code) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, filename, scanned_at, len(findings), source_code),
        )
        scan_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO findings (scan_id, line_number, rule_name, severity, "
            "message, suggestion) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (scan_id, f["line"], f["rule"], f["severity"], f["message"], f["suggestion"])
                for f in findings
            ],
        )
        conn.commit()
    return scan_id, scanned_at


def list_scans(db_path, user_id, limit=50):
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT scan_id, filename, scanned_at, total_findings FROM scans "
            "WHERE user_id = ? ORDER BY scan_id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_scan(db_path, user_id, scan_id):
    """Return one of the user's scans with source code and findings, or None."""
    with closing(connect(db_path)) as conn:
        scan = conn.execute(
            "SELECT * FROM scans WHERE scan_id = ? AND user_id = ?", (scan_id, user_id)
        ).fetchone()
        if scan is None:
            return None
        rows = conn.execute(
            "SELECT line_number, rule_name, severity, message, suggestion "
            "FROM findings WHERE scan_id = ? ORDER BY line_number, finding_id",
            (scan_id,),
        ).fetchall()
    result = dict(scan)
    del result["user_id"]  # no need to send it to the browser
    result["findings"] = [
        {
            "line": r["line_number"],
            "rule": r["rule_name"],
            "severity": r["severity"],
            "message": r["message"],
            "suggestion": r["suggestion"],
        }
        for r in rows
    ]
    return result


def delete_scan(db_path, user_id, scan_id):
    """Delete one of the user's scans. Returns True if it existed."""
    with closing(connect(db_path)) as conn:
        cur = conn.execute(
            "DELETE FROM scans WHERE scan_id = ? AND user_id = ?", (scan_id, user_id)
        )
        conn.commit()
        return cur.rowcount > 0


def get_stats(db_path, user_id):
    """Totals across the user's saved scans, for the dashboard."""
    with closing(connect(db_path)) as conn:
        total_scans = conn.execute(
            "SELECT COUNT(*) FROM scans WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
        by_severity = {"High": 0, "Medium": 0, "Low": 0}
        owned = "SELECT scan_id FROM scans WHERE user_id = ?"
        for row in conn.execute(
            f"SELECT severity, COUNT(*) AS n FROM findings WHERE scan_id IN ({owned}) "
            "GROUP BY severity",
            (user_id,),
        ):
            by_severity[row["severity"]] = row["n"]
        by_rule = {
            row["rule_name"]: row["n"]
            for row in conn.execute(
                f"SELECT rule_name, COUNT(*) AS n FROM findings WHERE scan_id IN ({owned}) "
                "GROUP BY rule_name ORDER BY n DESC",
                (user_id,),
            )
        }
    return {
        "total_scans": total_scans,
        "total_findings": sum(by_severity.values()),
        "by_severity": by_severity,
        "by_rule": by_rule,
    }