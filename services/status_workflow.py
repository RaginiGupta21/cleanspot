"""Allowed status transitions. Status is the lifecycle ON THE PLATFORM; it never means an
authority acted (that lives in the authority_responses table)."""
from __future__ import annotations

OPEN_STATUSES = ("new", "verified")

ALLOWED = {
    "new": {"verified", "rejected", "resolved"},
    "verified": {"resolved", "rejected"},
    "resolved": {"verified"},   # re-open if the problem returns
    "rejected": {"new"},        # moderator restores a wrongly rejected report
}


def can_transition(old: str, new: str) -> bool:
    return new in ALLOWED.get(old, set())


def require_transition(old: str, new: str) -> None:
    if not can_transition(old, new):
        raise ValueError(f"Status cannot change from '{old}' to '{new}'.")


def is_open(status: str) -> bool:
    return status in OPEN_STATUSES
