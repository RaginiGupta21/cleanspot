"""Create or upgrade the database (idempotent). Older databases keep working."""
from __future__ import annotations

from config import settings
from db.connection import get_conn

_AUTH_RESPONSES_NEW = """
CREATE TABLE authority_responses (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id     INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  response_type TEXT NOT NULL CHECK (response_type IN
                  ('forwarded','acknowledged','action_reported','cleared_confirmed')),
  reference     TEXT NOT NULL,
  logged_by     INTEGER REFERENCES users(id),
  actor_role    TEXT,
  actor_org     TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _cols(conn, table: str) -> set[str]:
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


def _tables(conn) -> set[str]:
    return {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _upgrade(conn) -> None:
    """Lightweight migrations for databases created by earlier versions."""
    if "recurrence_risk" not in _cols(conn, "hotspots"):
        conn.execute("ALTER TABLE hotspots ADD COLUMN recurrence_risk REAL")
    # v1 -> v2: authority_responses gained actor_role/actor_org and now points at users instead of admins
    if "actor_role" not in _cols(conn, "authority_responses"):
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.executescript(
            "ALTER TABLE authority_responses RENAME TO authority_responses_old;" + _AUTH_RESPONSES_NEW +
            "INSERT INTO authority_responses (id, report_id, response_type, reference, logged_by, actor_role, actor_org, created_at) "
            "SELECT id, report_id, response_type, reference, logged_by, CASE WHEN logged_by IS NULL THEN NULL ELSE 'admin' END, "
            "NULL, created_at FROM authority_responses_old; DROP TABLE authority_responses_old;")
        conn.execute("PRAGMA foreign_keys = ON")
    # v1 -> v2: old admins become users with the admin role (same ids, same password hashes)
    if "admins" in _tables(conn):
        conn.execute("INSERT OR IGNORE INTO users (id, username, password_hash, role, display_name, created_at) "
                     "SELECT id, username, password_hash, 'admin', username, created_at FROM admins")
        conn.execute("DROP TABLE admins")


def init_db() -> None:
    sql = settings.SCHEMA_PATH.read_text(encoding="utf-8")
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    try:
        conn.executescript(sql)
        _upgrade(conn)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {settings.DB_PATH}")
