import sqlite3
from contextlib import closing
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    scan_id        INTEGER PRIMARY KEY AUTOINCREMENT,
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
"""


def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path):
    with closing(connect(db_path)) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def save_scan(db_path, filename, source_code, findings):
    scanned_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(connect(db_path)) as conn:
        cur = conn.execute(
            "INSERT INTO scans (filename, scanned_at, total_findings, source_code) "
            "VALUES (?, ?, ?, ?)",
            (filename, scanned_at, len(findings), source_code),
        )
        scan_id = cur.lastrowid
        for f in findings:
            conn.execute(
                "INSERT INTO findings (scan_id, line_number, rule_name, "
                "severity, message, suggestion) VALUES (?, ?, ?, ?, ?, ?)",
                (scan_id, f["line"], f["rule"], f["severity"],
                 f["message"], f["suggestion"]),
            )
        conn.commit()
    return scan_id, scanned_at


def list_scans(db_path, limit=50):
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT scan_id, filename, scanned_at, total_findings "
            "FROM scans ORDER BY scan_id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_scan(db_path, scan_id):
    with closing(connect(db_path)) as conn:
        scan = conn.execute(
            "SELECT * FROM scans WHERE scan_id = ?", (scan_id,)
        ).fetchone()
        if scan is None:
            return None
        rows = conn.execute(
            "SELECT line_number, rule_name, severity, message, suggestion "
            "FROM findings WHERE scan_id = ? ORDER BY line_number, finding_id",
            (scan_id,),
        ).fetchall()

    result = dict(scan)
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


def delete_scan(db_path, scan_id):
    with closing(connect(db_path)) as conn:
        cur = conn.execute("DELETE FROM scans WHERE scan_id = ?", (scan_id,))
        conn.commit()
        return cur.rowcount > 0


def get_stats(db_path):
    with closing(connect(db_path)) as conn:
        total_scans = conn.execute("SELECT COUNT(*) FROM scans").fetchone()[0]

        by_severity = {"High": 0, "Medium": 0, "Low": 0}
        for row in conn.execute(
            "SELECT severity, COUNT(*) AS n FROM findings GROUP BY severity"
        ):
            by_severity[row["severity"]] = row["n"]

        by_rule = {
            row["rule_name"]: row["n"]
            for row in conn.execute(
                "SELECT rule_name, COUNT(*) AS n FROM findings "
                "GROUP BY rule_name ORDER BY n DESC"
            )
        }
    return {
        "total_scans": total_scans,
        "total_findings": sum(by_severity.values()),
        "by_severity": by_severity,
        "by_rule": by_rule,
    }