"""Create the database from schema.sql (idempotent)."""
from __future__ import annotations

from config import settings
from db.connection import get_conn


def _add_missing_columns(conn) -> None:
    """Lightweight migration so databases created by earlier versions keep working."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(hotspots)")}
    if "recurrence_risk" not in cols:
        conn.execute("ALTER TABLE hotspots ADD COLUMN recurrence_risk REAL")


def init_db() -> None:
    sql = settings.SCHEMA_PATH.read_text(encoding="utf-8")
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    try:
        conn.executescript(sql)
        _add_missing_columns(conn)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database ready at {settings.DB_PATH}")
