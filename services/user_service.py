"""Account administration (admin only). Every action is permission-checked and written to the audit log."""
from __future__ import annotations

import secrets

from config import settings
from db.connection import transaction
from db.repositories import users as users_repo
from services import auth
from services.rbac import Actor, require


def _audit(conn, actor: Actor, action, target=None, detail=None):
    users_repo.audit(conn, actor_id=actor.user_id, actor_name=actor.username, actor_role=actor.role,
                     action=action, target=target, detail=detail)


def temp_password() -> str:
    """16 characters, longer than every role's minimum."""
    return "Tmp-" + secrets.token_urlsafe(9)


def create_staff(actor: Actor, username: str, role: str, display_name: str = "", organisation: str = "") -> str:
    """Create an analyst / authority / admin account with a temporary password the person must change at first sign-in."""
    require(actor, "user.manage")
    if role not in ("analyst", "authority", "admin"):
        raise ValueError("Staff accounts must be analyst, authority or admin.")
    if role == "authority" and not organisation.strip():
        raise ValueError("Government accounts need an organisation or department name (it is shown beside their responses).")
    pw = temp_password()
    auth.create_user(username, pw, role, display_name=display_name, organisation=organisation,
                     must_change_password=True, created_by=actor.user_id)
    return pw


def list_users(actor: Actor):
    require(actor, "user.manage")
    with transaction() as conn:
        return [dict(r) for r in users_repo.list_users(conn)]


def set_active(actor: Actor, user_id: int, active: bool) -> None:
    require(actor, "user.manage")
    with transaction() as conn:
        row = users_repo.get_by_id(conn, user_id)
        if row is None:
            raise ValueError("User not found.")
        if row["id"] == actor.user_id:
            raise ValueError("You cannot deactivate your own account.")
        if row["role"] == "admin" and not active and users_repo.count_users(conn, "admin", active_only=True) <= 1:
            raise ValueError("You cannot deactivate the last active administrator.")
        users_repo.set_active(conn, user_id, active)
        _audit(conn, actor, "account_activated" if active else "account_deactivated", target=row["username"])


def reset_password(actor: Actor, user_id: int) -> str:
    """Issue a new temporary password (shown once). The user must change it at next sign-in."""
    require(actor, "user.manage")
    with transaction() as conn:
        row = users_repo.get_by_id(conn, user_id)
        if row is None:
            raise ValueError("User not found.")
        pw = temp_password()
        users_repo.set_password(conn, user_id, auth.hash_password(pw), must_change=True)
        _audit(conn, actor, "password_reset_by_admin", target=row["username"])
    return pw


def audit_log(actor: Actor, limit: int = 200):
    require(actor, "audit.view")
    with transaction() as conn:
        return [dict(r) for r in users_repo.list_audit(conn, limit)]
