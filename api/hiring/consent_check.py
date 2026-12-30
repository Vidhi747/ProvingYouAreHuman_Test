import sqlite3
from contextlib import closing

from api.db import DB_PATH


def has_valid_consent(session_id):
    if not session_id:
        return False

    try:
        with closing(sqlite3.connect(DB_PATH)) as conn:
            row = conn.execute(
                """
                SELECT choice
                FROM consents
                WHERE session_id = ?
                ORDER BY time DESC, rowid DESC
                LIMIT 1
                """,
                (session_id,)
            ).fetchone()

        return row is not None and row[0] == "accepted"

    except sqlite3.Error:
        return False


if __name__ == "__main__":
    print(
        "Missing session consent:",
        has_valid_consent("")
    )

    print(
        "Unknown session consent:",
        has_valid_consent("nonexistent-test-session")
    )