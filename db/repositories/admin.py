"""SQL for admins and the authority-response log."""
from __future__ import annotations


def create_admin(conn, username: str, password_hash: str) -> int:
    return conn.execute("INSERT INTO admins (username, password_hash) VALUES (?,?)",
                        (username, password_hash)).lastrowid


def get_admin(conn, username: str):
    return conn.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()


def set_password(conn, admin_id: int, password_hash: str):
    conn.execute("UPDATE admins SET password_hash=? WHERE id=?", (password_hash, admin_id))


def count_admins(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]


def add_authority_response(conn, report_id: int, response_type: str, reference: str, admin_id: int | None):
    conn.execute("INSERT INTO authority_responses (report_id, response_type, reference, logged_by) VALUES (?,?,?,?)",
                 (report_id, response_type, reference, admin_id))


def list_authority_responses(conn, report_id: int):
    return conn.execute("SELECT * FROM authority_responses WHERE report_id=? ORDER BY id", (report_id,)).fetchall()


def count_authority_responses(conn, include_synthetic: bool = False) -> int:
    return conn.execute("SELECT COUNT(*) FROM authority_responses a JOIN reports r ON r.id=a.report_id "
                        "WHERE (?=1 OR r.is_synthetic=0)", (int(include_synthetic),)).fetchone()[0]
