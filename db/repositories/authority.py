"""SQL for the authority-response log (what government staff reported doing, with references)."""
from __future__ import annotations


def add_response(conn, report_id: int, response_type: str, reference: str, logged_by: int | None,
                 actor_role: str | None, actor_org: str | None):
    conn.execute("INSERT INTO authority_responses (report_id, response_type, reference, logged_by, actor_role, actor_org)"
                 " VALUES (?,?,?,?,?,?)", (report_id, response_type, reference, logged_by, actor_role, actor_org))


def list_for_report(conn, report_id: int):
    return conn.execute("SELECT id, report_id, response_type, reference, actor_role, actor_org, created_at "
                        "FROM authority_responses WHERE report_id=? ORDER BY id", (report_id,)).fetchall()


def count_all(conn, include_synthetic: bool = False) -> int:
    return conn.execute("SELECT COUNT(*) FROM authority_responses a JOIN reports r ON r.id=a.report_id "
                        "WHERE (?=1 OR r.is_synthetic=0)", (int(include_synthetic),)).fetchone()[0]


def list_by_actor(conn, user_id: int, limit: int = 50):
    return conn.execute("SELECT a.id, r.public_id, a.response_type, a.reference, a.created_at FROM authority_responses a "
                        "JOIN reports r ON r.id=a.report_id WHERE a.logged_by=? ORDER BY a.id DESC LIMIT ?",
                        (user_id, limit)).fetchall()
