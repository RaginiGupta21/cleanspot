"""Moderator actions. Authority responses are recorded ONLY here, always with a reference."""
from __future__ import annotations

from config import settings
from db.connection import transaction
from db.repositories import admin as admin_repo
from db.repositories import reports as repo
from services.report_service import ReportError
from services.status_workflow import require_transition


def set_status(public_id: str, new_status: str, admin_id: int, note: str | None = None) -> None:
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


def log_authority_response(public_id: str, response_type: str, reference: str, admin_id: int) -> None:
    if response_type not in settings.AUTHORITY_RESPONSE_LABELS:
        raise ReportError("Unknown response type.")
    reference = (reference or "").strip()
    if len(reference) < 3:
        raise ReportError("A reference is required (ticket number, email date, letter number...).")
    with transaction() as conn:
        rep = repo.get_by_public_id(conn, public_id)
        if rep is None:
            raise ReportError("Report not found.")
        admin_repo.add_authority_response(conn, rep["id"], response_type, reference, admin_id)
