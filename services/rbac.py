"""Role-based access control (authorization).

Authentication answers "who are you?" (services/auth.py). Authorization answers "what may you do?" (this file).
Every sensitive service function calls require(), so rules hold even if a page forgets to hide a button.

Roles
  guest      not signed in; can browse public pages, report and vote anonymously
  citizen    optional account for reporting and tracking own reports across visits
  analyst    reads analytics, runs analytics, trains the model, exports anonymised data
  authority  government staff: reads analytics and logs official responses (with references)
  admin      platform administrator: moderates reports, manages accounts, reads the audit log

Separation of duties: staff accounts cannot report or vote (that keeps community evidence separate from
institutional action), only 'authority' can record that an authority acknowledged or acted, and an
administrator cannot record authority action on someone's behalf (an admin may only record 'forwarded').
"""
from __future__ import annotations

from dataclasses import dataclass

from config import settings

PERMISSIONS: dict[str, set[str]] = {
    "report.create": {"guest", "citizen"},
    "feedback.vote": {"guest", "citizen"},
    "report.view_own": {"citizen"},
    "analytics.view": {"analyst", "authority", "admin"},
    "analytics.run": {"analyst", "admin"},
    "model.train": {"analyst", "admin"},
    "export.data": {"analyst", "admin"},
    "report.moderate": {"admin"},
    "authority.respond": {"authority"},
    "authority.forward": {"authority", "admin"},
    "user.manage": {"admin"},
    "audit.view": {"admin"},
    "account.manage": {"citizen", "analyst", "authority", "admin"},
}

# Which permission is needed to record each kind of authority response
RESPONSE_PERMISSION = {
    "forwarded": "authority.forward",
    "acknowledged": "authority.respond",
    "action_reported": "authority.respond",
    "cleared_confirmed": "authority.respond",
}


class PermissionDenied(PermissionError):
    """Raised when an actor lacks the permission for an action."""


@dataclass(frozen=True)
class Actor:
    user_id: int | None
    username: str
    role: str
    organisation: str | None = None
    display_name: str | None = None
    must_change_password: bool = False

    @property
    def is_guest(self) -> bool:
        return self.role == "guest"

    @property
    def label(self) -> str:
        return self.display_name or self.username


GUEST = Actor(user_id=None, username="guest", role="guest")


def can(actor: Actor, permission: str) -> bool:
    return actor.role in PERMISSIONS.get(permission, set())


def require(actor: Actor, permission: str) -> None:
    if not can(actor, permission):
        raise PermissionDenied(f"Your role ({settings.ROLE_LABELS.get(actor.role, actor.role)}) is not allowed to do this.")


def permission_matrix() -> list[dict]:
    """Table for documentation and the in-app guide."""
    roles = ["guest", "citizen", "analyst", "authority", "admin"]
    return [{"permission": p, **{r: (r in rs) for r in roles}} for p, rs in PERMISSIONS.items()]


PERMISSION_LABELS = {
    "report.create": "Submit a report",
    "feedback.vote": "Confirm or dispute a report",
    "report.view_own": "See my own reports",
    "analytics.view": "View analytics and model results",
    "analytics.run": "Recompute hotspots and priorities",
    "model.train": "Train the prediction model",
    "export.data": "Export anonymised data",
    "report.moderate": "Verify, reject or resolve reports",
    "authority.respond": "Record official authority responses",
    "authority.forward": "Record that a report was forwarded",
    "user.manage": "Create and manage staff accounts",
    "audit.view": "Read the audit log",
    "account.manage": "Manage own account and password",
}
