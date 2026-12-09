"""SQL for accounts and the audit log."""
from __future__ import annotations


def create_user(conn, *, username, password_hash, role, display_name=None, organisation=None,
                must_change_password=False, recovery_hash=None, created_by=None) -> int:
    return conn.execute(
        "INSERT INTO users (username, password_hash, role, display_name, organisation, must_change_password,"
        " recovery_hash, created_by) VALUES (?,?,?,?,?,?,?,?)",
        (username, password_hash, role, display_name, organisation, int(must_change_password), recovery_hash,
         created_by)).lastrowid


def get_by_username(conn, username: str):
    return conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def get_by_id(conn, user_id: int):
    return conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()


def list_users(conn):
    return conn.execute("SELECT id, username, role, display_name, organisation, is_active, must_change_password,"
                        " created_at, last_login_at FROM users ORDER BY role, username").fetchall()


def count_users(conn, role: str | None = None, active_only: bool = False) -> int:
    sql, params = "SELECT COUNT(*) FROM users WHERE 1=1", []
    if role:
        sql += " AND role=?"
        params.append(role)
    if active_only:
        sql += " AND is_active=1"
    return conn.execute(sql, params).fetchone()[0]


def set_password(conn, user_id: int, password_hash: str, must_change: bool = False):
    conn.execute("UPDATE users SET password_hash=?, must_change_password=?, failed_logins=0, locked_until=NULL WHERE id=?",
                 (password_hash, int(must_change), user_id))


def set_recovery(conn, user_id: int, recovery_hash: str):
    conn.execute("UPDATE users SET recovery_hash=? WHERE id=?", (recovery_hash, user_id))


def set_active(conn, user_id: int, active: bool):
    conn.execute("UPDATE users SET is_active=? WHERE id=?", (int(active), user_id))


def record_login_success(conn, user_id: int):
    conn.execute("UPDATE users SET failed_logins=0, locked_until=NULL, last_login_at=datetime('now') WHERE id=?", (user_id,))


def record_login_failure(conn, user_id: int, max_failures: int, lock_minutes: int) -> bool:
    """Increment the failure counter; lock the account when the limit is reached. Returns True if now locked."""
    conn.execute("UPDATE users SET failed_logins = failed_logins + 1 WHERE id=?", (user_id,))
    n = conn.execute("SELECT failed_logins FROM users WHERE id=?", (user_id,)).fetchone()[0]
    if n >= max_failures:
        conn.execute("UPDATE users SET locked_until=datetime('now', ?), failed_logins=0 WHERE id=?",
                     (f"+{int(lock_minutes)} minutes", user_id))
        return True
    return False


def is_locked(conn, user_id: int) -> bool:
    return conn.execute("SELECT 1 FROM users WHERE id=? AND locked_until IS NOT NULL AND locked_until > datetime('now')",
                        (user_id,)).fetchone() is not None


# ------------------------------------------------------------------- audit log
def audit(conn, *, actor_id, actor_name, actor_role, action: str, target: str | None = None, detail: str | None = None):
    conn.execute("INSERT INTO audit_log (actor_id, actor_name, actor_role, action, target, detail) VALUES (?,?,?,?,?,?)",
                 (actor_id, actor_name, actor_role, action, target, (detail or "")[:500] or None))


def list_audit(conn, limit: int = 200):
    return conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
