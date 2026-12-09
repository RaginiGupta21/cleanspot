import sqlite3

from config import settings
from db.migrations import init_db

OLD = """
CREATE TABLE admins (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
                     created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE reports (id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT UNIQUE NOT NULL, category TEXT NOT NULL,
  description TEXT, severity INTEGER NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, location_label TEXT,
  status TEXT NOT NULL DEFAULT 'new', resolution_source TEXT, reporter_hash TEXT NOT NULL, is_synthetic INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')), updated_at TEXT NOT NULL DEFAULT (datetime('now')), resolved_at TEXT);
CREATE TABLE authority_responses (id INTEGER PRIMARY KEY AUTOINCREMENT, report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  response_type TEXT NOT NULL, reference TEXT NOT NULL, logged_by INTEGER REFERENCES admins(id),
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE hotspots (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, cluster_label INTEGER, label TEXT);
"""


def test_v1_database_is_upgraded_without_losing_data(tmp_db):
    settings.DB_PATH.unlink()
    conn = sqlite3.connect(settings.DB_PATH)
    conn.executescript(OLD)
    conn.execute("INSERT INTO admins (username, password_hash) VALUES ('olduser', 'pbkdf2_sha256$1$aa$bb')")
    conn.execute("INSERT INTO reports (public_id, category, severity, latitude, longitude, reporter_hash) "
                 "VALUES ('CS-OLD111','other',2,28.6,77.2,'h')")
    conn.execute("INSERT INTO authority_responses (report_id, response_type, reference, logged_by) VALUES (1,'acknowledged','REF-9',1)")
    conn.commit(); conn.close()

    init_db()
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    u = conn.execute("SELECT username, role, password_hash FROM users").fetchone()
    assert (u["username"], u["role"], u["password_hash"]) == ("olduser", "admin", "pbkdf2_sha256$1$aa$bb")
    r = conn.execute("SELECT reference, logged_by, actor_role FROM authority_responses").fetchone()
    assert (r["reference"], r["logged_by"], r["actor_role"]) == ("REF-9", 1, "admin")
    assert "admins" not in {x[0] for x in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "recurrence_risk" in {x[1] for x in conn.execute("PRAGMA table_info(hotspots)")}
    conn.close()
    init_db()   # running it twice is safe
