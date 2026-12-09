"""Moderation and authority-response logging. Permission-checked and audited."""
from __future__ import annotations

from config import settings
from db.connection import transaction
from db.repositories import authority as authority_repo
from db.repositories import reports as repo
from db.repositories import users as users_repo
from services.rbac import RESPONSE_PERMISSION, Actor, require
from services.report_service import ReportError
from services.status_workflow import require_transition


def _audit(conn, actor: Actor, action, target=None, detail=None):
    users_repo.audit(conn, actor_id=actor.user_id, actor_name=actor.username, actor_role=actor.role,
                     action=action, target=target, detail=detail)


def set_status(actor: Actor, public_id: str, new_status: str, note: str | None = None) -> None:
    """Moderator action: verify, reject, resolve or reopen a report (administrators only)."""
    require(actor, "report.moderate")
    with transaction() as conn:
        rep = repo.get_by_public_id(conn, public_id)
        if rep is None:
            raise ReportError("Report not found.")
        try:
            require_transition(rep["status"], new_status)
        except ValueError as exc:
            raise ReportError(str(exc)) from exc
        repo.update_status(conn, rep["id"], new_status, "admin" if new_status == "resolved" else None)
        repo.add_status_history(conn, rep["id"], rep["status"], new_status, "admin", (note or "").strip() or None)
        _audit(conn, actor, f"report_{new_status}", target=public_id, detail=(note or "")[:200])


def log_authority_response(actor: Actor, public_ids: list[str] | str, response_type: str, reference: str) -> int:
    """Record that an authority forwarded / acknowledged / acted, with evidence. Returns the number of reports updated.

    Only government accounts may record acknowledged / action_reported / cleared_confirmed.
    A moderator may record only 'forwarded' (the moderator really did forward it).
    """
    if response_type not in settings.AUTHORITY_RESPONSE_LABELS:
        raise ReportError("Unknown response type.")
    require(actor, RESPONSE_PERMISSION[response_type])
    reference = (reference or "").strip()
    if len(reference) < 3:
        raise ReportError("A reference is required (ticket number, email date, letter number...).")
    ids = [public_ids] if isinstance(public_ids, str) else list(public_ids)
    if not ids:
        raise ReportError("Select at least one report.")
    with transaction() as conn:
        for pid in ids:
            rep = repo.get_by_public_id(conn, pid.strip().upper())
            if rep is None:
                raise ReportError(f"Report {pid} not found.")
            authority_repo.add_response(conn, rep["id"], response_type, reference, actor.user_id, actor.role,
                                        actor.organisation)
        _audit(conn, actor, f"authority_{response_type}", target=", ".join(ids)[:200], detail=reference[:200])
    return len(ids)
