"""Business rules for submitting reports, voting and reading public data."""
from __future__ import annotations

import secrets
from datetime import timedelta

import pandas as pd

from config import settings
from db.connection import transaction
from db.repositories import authority as authority_repo
from db.repositories import feedback as fb_repo
from db.repositories import reports as repo
from services import geo, image_service, privacy, timeutil
from services.status_workflow import is_open, require_transition

_ID_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion


class ReportError(ValueError):
    """User-facing validation / rule violation."""


def new_public_id(conn) -> str:
    while True:
        pid = "CS-" + "".join(secrets.choice(_ID_ALPHABET) for _ in range(6))
        if not repo.public_id_exists(conn, pid):
            return pid


def validate(category, severity, description, latitude, longitude) -> str:
    if category not in settings.CATEGORIES:
        raise ReportError("Please choose a valid category.")
    if severity not in settings.SEVERITY_LABELS:
        raise ReportError("Severity must be between 1 and 4.")
    if latitude is None or longitude is None:
        raise ReportError("Please pick the location on the map.")
    if not geo.in_bbox(latitude, longitude, settings.BBOX):
        raise ReportError("That location is outside the pilot area.")
    description = (description or "").strip()
    if len(description) > settings.MAX_DESCRIPTION_CHARS:
        raise ReportError(f"Description is longer than {settings.MAX_DESCRIPTION_CHARS} characters.")
    return privacy.redact_pii(description)


def nearby_open(latitude, longitude, include_synthetic=False) -> list[dict]:
    with transaction() as conn:
        return repo.find_nearby(conn, latitude, longitude, settings.NEARBY_WARN_RADIUS_M,
                                include_synthetic=include_synthetic)


def submit_report(*, token: str, category: str, severity: int, description: str | None,
                  latitude: float | None, longitude: float | None, location_label: str | None = None,
                  photo_bytes: bytes | None = None) -> str:
    """Validate, apply anti-spam rules, store. Returns the public report ID."""
    if photo_bytes and settings.DEMO_MODE:
        raise ReportError("Photo upload is switched off in the public demo. Submit the report without a photo.")
    description = validate(category, severity, description, latitude, longitude)
    label = privacy.redact_pii((location_label or "").strip())[:120] or None
    reporter = privacy.hash_token(token)
    saved_name = None
    try:
        with transaction() as conn:
            if repo.count_by_reporter_since(conn, reporter, timeutil.hours_ago(24)) >= settings.MAX_REPORTS_PER_DAY_PER_TOKEN:
                raise ReportError("Daily report limit reached. Please try again tomorrow.")
            if repo.count_since(conn, timeutil.hours_ago(1)) >= settings.MAX_REPORTS_PER_HOUR_GLOBAL:
                raise ReportError("The service is busy right now. Please try again in a little while.")
            dup = repo.find_nearby(conn, latitude, longitude, settings.DUP_RADIUS_M, statuses=("new", "verified", "resolved"),
                                   category=category, since=timeutil.hours_ago(settings.DUP_WINDOW_HOURS),
                                   reporter_hash=reporter, include_synthetic=True, limit=1)
            if dup:
                raise ReportError(f"You already reported this spot recently ({dup[0]['public_id']}). "
                                  "Open it in the Issue Tracker instead.")
            sha = None
            if photo_bytes:
                saved_name, sha = image_service.save_image(photo_bytes)  # raises ImageError
                if repo.photo_hash_exists(conn, sha):
                    raise ReportError("This exact photo was already submitted. Please take a fresh photo.")
            public_id = new_public_id(conn)
            rid = repo.insert_report(conn, public_id=public_id, category=category, description=description or None,
                                     severity=severity, latitude=latitude, longitude=longitude,
                                     location_label=label, reporter_hash=reporter)
            repo.add_status_history(conn, rid, None, "new", "system", "Report submitted by community member")
            if saved_name:
                repo.add_photo(conn, rid, saved_name, sha)
        return public_id
    except Exception as exc:
        if saved_name:
            image_service.delete_image(saved_name)  # don't leave orphan files
        if isinstance(exc, image_service.ImageError):
            raise ReportError(str(exc)) from exc
        raise


def cast_vote(token: str, public_id: str, feedback_type: str) -> str:
    """Record one (changeable) vote. Returns a short message for the UI."""
    if feedback_type not in settings.FEEDBACK_LABELS:
        raise ReportError("Unknown feedback type.")
    voter = privacy.hash_token(token)
    with transaction() as conn:
        rep = repo.get_by_public_id(conn, public_id)
        if rep is None:
            raise ReportError("Report not found.")
        if not is_open(rep["status"]):
            raise ReportError("Feedback is only accepted on open reports.")
        if rep["reporter_hash"] == voter:
            raise ReportError("You can't give feedback on your own report.")
        fb_repo.upsert_vote(conn, rep["id"], voter, feedback_type)
        msg = "Thanks, your feedback was recorded."
        cleaned = fb_repo.vote_counts(conn, rep["id"]).get("looks_cleaned", 0)
        if cleaned >= settings.COMMUNITY_RESOLVE_VOTES:
            require_transition(rep["status"], "resolved")
            repo.update_status(conn, rep["id"], "resolved", "community")
            repo.add_status_history(conn, rep["id"], rep["status"], "resolved", "community",
                                    f"{cleaned} independent 'looks cleaned' votes. Not confirmed by any authority.")
            msg = "Thanks. Enough people reported it looks cleaned, so it is now marked resolved by the community."
    return msg


def public_reports(include_synthetic: bool = False) -> pd.DataFrame:
    """Reports safe to show publicly: no reporter hash, rounded coordinates, rejected hidden."""
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic)
    df = df[df["status"] != "rejected"].drop(columns=["reporter_hash"]).copy()
    df["latitude"] = df["latitude"].map(privacy.round_coord)
    df["longitude"] = df["longitude"].map(privacy.round_coord)
    return df.reset_index(drop=True)


def report_detail(public_id: str, token: str | None = None) -> dict | None:
    with transaction() as conn:
        rep = repo.get_by_public_id(conn, public_id)
        if rep is None or rep["status"] == "rejected":
            return None
        d = dict(rep)
        my_vote = fb_repo.get_vote(conn, rep["id"], privacy.hash_token(token)) if token else None
        own = bool(token) and rep["reporter_hash"] == privacy.hash_token(token)
        d.pop("reporter_hash")
        d["latitude"] = privacy.round_coord(d["latitude"])
        d["longitude"] = privacy.round_coord(d["longitude"])
        return {
            "report": d,
            "photos": [dict(p) for p in repo.get_photos(conn, rep["id"])],
            "history": [dict(h) for h in repo.get_history(conn, rep["id"])],
            "votes": fb_repo.vote_counts(conn, rep["id"]),
            "authority": [dict(a) for a in authority_repo.list_for_report(conn, rep["id"])],
            "my_vote": my_vote,
            "is_own": own,
        }


def my_reports(identity_key: str) -> pd.DataFrame:
    """Reports submitted under this identity key (a signed-in citizen's own reports)."""
    me = privacy.hash_token(identity_key)
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic=False)
    df = df[df["reporter_hash"] == me].drop(columns=["reporter_hash"])
    return df.reset_index(drop=True)
