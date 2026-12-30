import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "audit.db"


class _ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _connect():
    return sqlite3.connect(DB_PATH, factory=_ClosingConnection)


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                channel TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS consents (
                session_id TEXT NOT NULL,
                choice TEXT NOT NULL,
                notice_version TEXT NOT NULL,
                time TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS module_results (
                session_id TEXT NOT NULL,
                module TEXT NOT NULL,
                score REAL NOT NULL,
                confidence REAL NOT NULL,
                signals TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS challenges (
                session_id TEXT NOT NULL,
                challenge_type TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                passed INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS verdicts (
                session_id TEXT PRIMARY KEY,
                verdict TEXT NOT NULL,
                risk REAL NOT NULL,
                reasons TEXT NOT NULL,
                issued_at TEXT NOT NULL,
                signature TEXT NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0
            )
            """
        )


def create_session(session_id, channel="video", status="active"):
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO sessions (session_id, channel, status, created_at) VALUES (?, ?, ?, ?)",
            (session_id, channel, status, _now_iso()),
        )


def update_session_status(session_id, status):
    with _connect() as conn:
        conn.execute(
            "UPDATE sessions SET status = ? WHERE session_id = ?",
            (status, session_id),
        )


def save_consent(session_id, choice, notice_version="v0.1"):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO consents (session_id, choice, notice_version, time) VALUES (?, ?, ?, ?)",
            (session_id, choice, notice_version, _now_iso()),
        )


def save_module_result(session_id, module, score, confidence, signals):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO module_results (session_id, module, score, confidence, signals) VALUES (?, ?, ?, ?, ?)",
            (session_id, module, score, confidence, json.dumps(signals)),
        )


def save_verdict(session_id, verdict, risk, reasons, issued_at, signature):
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO verdicts
            (session_id, verdict, risk, reasons, issued_at, signature, revoked)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (session_id, verdict, risk, json.dumps(reasons), issued_at, signature),
        )


def revoke_verdict(session_id):
    with _connect() as conn:
        conn.execute("UPDATE verdicts SET revoked = 1 WHERE session_id = ?", (session_id,))


def is_verdict_revoked(session_id):
    with _connect() as conn:
        row = conn.execute(
            "SELECT revoked FROM verdicts WHERE session_id = ?", (session_id,)
        ).fetchone()
    return bool(row and row[0] == 1)


def withdraw_consent(session_id, notice_version="v0.1"):
    with _connect() as conn:
        conn.execute("DELETE FROM module_results WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM challenges WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM verdicts WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM consents WHERE session_id = ?", (session_id,))
        conn.execute(
            "INSERT INTO consents (session_id, choice, notice_version, time) VALUES (?, ?, ?, ?)",
            (session_id, "withdrawn", notice_version, _now_iso()),
        )
        conn.execute("UPDATE sessions SET status = 'withdrawn' WHERE session_id = ?", (session_id,))


def cleanup_expired_records(retention_days=30):
    now = _now_iso()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
    with _connect() as conn:
        conn.execute("DELETE FROM challenges WHERE expires_at < ?", (now,))
        old_sessions = conn.execute(
            "SELECT session_id FROM sessions WHERE created_at < ?", (cutoff,)
        ).fetchall()
        for (sid,) in old_sessions:
            conn.execute("DELETE FROM module_results WHERE session_id = ?", (sid,))
            conn.execute("DELETE FROM consents WHERE session_id = ?", (sid,))
            conn.execute("DELETE FROM verdicts WHERE session_id = ?", (sid,))
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (sid,))
    return len(old_sessions)


if __name__ == "__main__":
    init_db()
    create_session("test123", channel="video")
    save_consent("test123", "accept", notice_version="v0.1")
    save_module_result("test123", "detection.video", 0.12, 0.85, [])
    save_verdict("test123", "verify", 0.12, [], _now_iso(), "<sig>")
    print("Revoked before:", is_verdict_revoked("test123"))
    revoke_verdict("test123")
    print("Revoked after:", is_verdict_revoked("test123"))
    withdraw_consent("test123", notice_version="v0.1")
    print("Consent withdrawn and module/verdict rows deleted!")
    print("Old sessions cleaned up:", cleanup_expired_records(retention_days=30))