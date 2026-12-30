"""Storage for users, sessions, scans and findings.

Two databases are supported with the same code:
  * SQLite (default): one file next to the app. Nothing to install or set up.
  * MySQL: set DATABASE_URL, for example
        mysql://user:password@host:3306/bugsense
    Add ?ssl=true to encrypt the connection (needed by most hosted databases), and
    &ssl_ca=/path/to/ca.pem if the provider gives you its own certificate file.

Every function takes `target`: a SQLite file path or a mysql:// address.
"""

import json
import sqlite3
import ssl as ssl_module
from contextlib import closing
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, unquote, urlparse

try:  # only needed when MySQL is used
    import pymysql
    import pymysql.cursors

    INTEGRITY_ERRORS = (sqlite3.IntegrityError, pymysql.err.IntegrityError)
except ImportError:  # pragma: no cover
    pymysql = None
    INTEGRITY_ERRORS = (sqlite3.IntegrityError,)

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0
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

-- One row per failed login or sign-up try. Used only to slow down guessing.
CREATE TABLE IF NOT EXISTS auth_attempts (
    attempt_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL,
    `key`        TEXT NOT NULL,
    attempted_at TEXT NOT NULL
);

-- The AI's second opinion on a scan. Saved so a repeat click costs nothing.
CREATE TABLE IF NOT EXISTS ai_reviews (
    scan_id    INTEGER PRIMARY KEY REFERENCES scans(scan_id) ON DELETE CASCADE,
    model      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    findings   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_attempts ON auth_attempts(kind, `key`, attempted_at);
CREATE INDEX IF NOT EXISTS idx_findings_scan ON findings(scan_id);
CREATE INDEX IF NOT EXISTS idx_scans_user ON scans(user_id);
"""



# MySQL needs its own spelling: AUTO_INCREMENT, sized VARCHARs for indexed columns, LONGTEXT for
# big text (a TEXT column holds only 64 KB, but uploads can be 1 MB), and no "IF NOT EXISTS" on
# indexes. Dates are ISO text in both databases, so the two behave the same.
MYSQL_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        user_id       INT AUTO_INCREMENT PRIMARY KEY,
        name          VARCHAR(255) NOT NULL,
        email         VARCHAR(254) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        created_at    VARCHAR(40)  NOT NULL,
        is_admin      TINYINT      NOT NULL DEFAULT 0
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash VARCHAR(64) PRIMARY KEY,
        user_id    INT NOT NULL,
        expires_at VARCHAR(40) NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS scans (
        scan_id        INT AUTO_INCREMENT PRIMARY KEY,
        user_id        INT NOT NULL,
        filename       TEXT NOT NULL,
        scanned_at     VARCHAR(40) NOT NULL,
        total_findings INT NOT NULL,
        source_code    LONGTEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS findings (
        finding_id  INT AUTO_INCREMENT PRIMARY KEY,
        scan_id     INT NOT NULL,
        line_number INT NOT NULL,
        rule_name   VARCHAR(100) NOT NULL,
        severity    VARCHAR(20)  NOT NULL,
        message     TEXT NOT NULL,
        suggestion  TEXT NOT NULL,
        FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS auth_attempts (
        attempt_id   INT AUTO_INCREMENT PRIMARY KEY,
        kind         VARCHAR(32)  NOT NULL,
        `key`        VARCHAR(320) NOT NULL,
        attempted_at VARCHAR(40)  NOT NULL,
        INDEX idx_attempts (kind, `key`, attempted_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS ai_reviews (
        scan_id    INT PRIMARY KEY,
        model      VARCHAR(100) NOT NULL,
        created_at VARCHAR(40)  NOT NULL,
        findings   LONGTEXT     NOT NULL,
        FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]
MYSQL_TABLES_DROP_ORDER = ["ai_reviews", "findings", "auth_attempts", "sessions", "scans", "users"]


def is_mysql(target):
    return str(target).startswith(("mysql://", "mysql+pymysql://"))


class Connection:
    """Gives SQLite and MySQL the same small interface.

    SQL is written once with ? placeholders. For MySQL they are turned into %s.
    Rows can be read by column name (row["email"]) in both.
    """

    def __init__(self, raw, mysql):
        self.raw, self.mysql = raw, mysql

    def _sql(self, sql):
        return sql.replace("%", "%%").replace("?", "%s") if self.mysql else sql

    def execute(self, sql, params=()):
        if self.mysql:
            cur = self.raw.cursor()
            cur.execute(self._sql(sql), params)
            return cur
        return self.raw.execute(sql, params)

    def executemany(self, sql, rows):
        rows = list(rows)
        if not rows:
            return
        if self.mysql:
            self.raw.cursor().executemany(self._sql(sql), rows)
        else:
            self.raw.executemany(sql, rows)

    def commit(self):
        self.raw.commit()

    def close(self):
        self.raw.close()


def _mysql_connect(target):
    if pymysql is None:
        raise RuntimeError("MySQL needs the pymysql package: pip install pymysql cryptography")
    url = urlparse(target.replace("mysql+pymysql://", "mysql://", 1))
    query = parse_qs(url.query)
    options = {
        "host": url.hostname or "localhost",
        "port": url.port or 3306,
        "user": unquote(url.username or ""),
        "password": unquote(url.password or ""),
        "database": url.path.lstrip("/"),
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "connect_timeout": 10,
        "autocommit": False,
    }
    wants_tls = query.get("ssl", ["false"])[0].lower() in ("1", "true", "required") or "ssl_ca" in query
    if wants_tls:
        # Checks the certificate and the host name, so nobody can pose as the database.
        options["ssl"] = ssl_module.create_default_context(cafile=query.get("ssl_ca", [None])[0])
    return pymysql.connect(**options)


def connect(target):
    if is_mysql(target):
        return Connection(_mysql_connect(target), True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return Connection(conn, False)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db(db_path):
    with closing(connect(db_path)) as conn:
        if conn.mysql:
            for statement in MYSQL_SCHEMA:
                conn.execute(statement)
            conn.commit()
            return
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(scans)")]
        if columns and "user_id" not in columns:
            raise RuntimeError(
                "bugsense.db was created by an older version that had no user accounts. "
                "Stop the server, delete the file bugsense.db, and start it again."
            )
        conn.raw.executescript(SQLITE_SCHEMA)
        # Databases made before the admin feature have no is_admin column yet.
        user_columns = [row["name"] for row in conn.execute("PRAGMA table_info(users)")]
        if "is_admin" not in user_columns:
            conn.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        conn.commit()


def reset_database(target):
    """Empty a MySQL database completely. Used by the tests only. (A SQLite test starts from a new file.)"""
    if not is_mysql(target):
        return
    with closing(connect(target)) as conn:
        conn.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in MYSQL_TABLES_DROP_ORDER:
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.execute("SET FOREIGN_KEY_CHECKS = 1")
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
        except INTEGRITY_ERRORS:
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
            "SELECT users.user_id, users.name, users.email, users.is_admin FROM sessions "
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
            "SELECT COUNT(*) AS n FROM scans WHERE user_id = ?", (user_id,)
        ).fetchone()["n"]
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


# ---- Admin (totals only, never source code) --------------------------------


def set_admin(db_path, email, is_admin=True):
    """Give or remove admin rights. Returns True if the account exists.

    This is only called from make_admin.py on the server, never from the website.
    """
    with closing(connect(db_path)) as conn:
        cur = conn.execute(
            "UPDATE users SET is_admin = ? WHERE email = ?",
            (1 if is_admin else 0, email.strip().lower()),
        )
        conn.commit()
        return cur.rowcount > 0


def get_admin_overview(db_path, days=14):
    """System-wide totals for the admin dashboard.

    Deliberately has no source code, no file names and no finding text: an admin
    can see how the system is used, not what people scanned.
    """
    today = datetime.now(timezone.utc).date()
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    with closing(connect(db_path)) as conn:
        total_users = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        new_users = conn.execute(
            "SELECT COUNT(*) AS n FROM users WHERE created_at >= ?", (week_ago,)
        ).fetchone()["n"]
        total_scans = conn.execute("SELECT COUNT(*) AS n FROM scans").fetchone()["n"]
        scans_week = conn.execute(
            "SELECT COUNT(*) AS n FROM scans WHERE scanned_at >= ?", (week_ago,)
        ).fetchone()["n"]

        by_severity = {"High": 0, "Medium": 0, "Low": 0}
        for row in conn.execute("SELECT severity, COUNT(*) AS n FROM findings GROUP BY severity"):
            by_severity[row["severity"]] = row["n"]

        by_rule = [
            {"rule": row["rule_name"], "count": row["n"]}
            for row in conn.execute(
                "SELECT rule_name, COUNT(*) AS n FROM findings "
                "GROUP BY rule_name ORDER BY n DESC, rule_name LIMIT 10"
            )
        ]

        per_day = {
            row["day"]: row["n"]
            for row in conn.execute(
                "SELECT substr(scanned_at, 1, 10) AS day, COUNT(*) AS n FROM scans "
                "WHERE scanned_at >= ? GROUP BY day",
                ((datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat(),),
            )
        }
        scans_per_day = []
        for offset in range(days - 1, -1, -1):
            day = (today - timedelta(days=offset)).isoformat()
            scans_per_day.append({"date": day, "scans": per_day.get(day, 0)})

        users = [
            dict(row)
            for row in conn.execute(
                "SELECT users.user_id, users.name, users.email, users.created_at, "
                "users.is_admin, COUNT(scans.scan_id) AS scan_count, "
                "MAX(scans.scanned_at) AS last_scan "
                "FROM users LEFT JOIN scans ON scans.user_id = users.user_id "
                "GROUP BY users.user_id, users.name, users.email, users.created_at, users.is_admin "
                "ORDER BY users.user_id"
            )
        ]

    total_findings = sum(by_severity.values())
    return {
        "generated_at": _now(),
        "total_users": total_users,
        "new_users_7d": new_users,
        "total_scans": total_scans,
        "scans_7d": scans_week,
        "total_findings": total_findings,
        "avg_findings_per_scan": round(total_findings / total_scans, 1) if total_scans else 0,
        "by_severity": by_severity,
        "top_rules": by_rule,
        "scans_per_day": scans_per_day,
        "users": users,
    }


# ---- Rate limiting (slows down password guessing and sign-up spam) ----------


def record_attempt(db_path, kind, key, at=None):
    """Remember one try. Rows older than a day are removed to keep the table small."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    with closing(connect(db_path)) as conn:
        conn.execute("DELETE FROM auth_attempts WHERE attempted_at < ?", (cutoff,))
        conn.execute(
            "INSERT INTO auth_attempts (kind, `key`, attempted_at) VALUES (?, ?, ?)",
            (kind, key, at or _now()),
        )
        conn.commit()


def recent_attempts(db_path, kind, key, window_seconds):
    """Timestamps (oldest first) of tries inside the window, as datetimes."""
    since = (datetime.now(timezone.utc) - timedelta(seconds=window_seconds)).isoformat(
        timespec="seconds"
    )
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT attempted_at FROM auth_attempts "
            "WHERE kind = ? AND `key` = ? AND attempted_at >= ? ORDER BY attempted_at",
            (kind, key, since),
        ).fetchall()
    return [datetime.fromisoformat(r["attempted_at"]) for r in rows]


def clear_attempts(db_path, kind, key):
    with closing(connect(db_path)) as conn:
        conn.execute("DELETE FROM auth_attempts WHERE kind = ? AND `key` = ?", (kind, key))
        conn.commit()


# ---- AI reviews ------------------------------------------------------------


def save_ai_review(db_path, scan_id, model, findings):
    with closing(connect(db_path)) as conn:
        conn.execute(
            "REPLACE INTO ai_reviews (scan_id, model, created_at, findings) "
            "VALUES (?, ?, ?, ?)",
            (scan_id, model, _now(), json.dumps(findings)),
        )
        conn.commit()


def get_ai_review(db_path, scan_id):
    """The saved review for a scan, or None. Check the scan's owner before calling this."""
    with closing(connect(db_path)) as conn:
        row = conn.execute(
            "SELECT model, created_at, findings FROM ai_reviews WHERE scan_id = ?", (scan_id,)
        ).fetchone()
    if row is None:
        return None
    return {"model": row["model"], "created_at": row["created_at"], "findings": json.loads(row["findings"])}