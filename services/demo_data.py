"""Demo and first-run helpers shared by the scripts and the web app.

* seed_synthetic(): insert clearly-flagged synthetic reports (is_synthetic=1).
* create_demo_accounts(): one account per role with PUBLIC passwords (demo only).
* ensure_demo_environment(): what a public demo does on first start (only when CLEANSPOT_DEMO is on).
* ensure_bootstrap_admin(): create the first administrator from host secrets when no terminal is available.
"""
from __future__ import annotations

import pandas as pd

from analytics.synthetic import generate
from config import settings
from db.connection import transaction
from db.repositories import reports as repo
from db.repositories import users as users_repo
from services import auth, report_service, timeutil

# username, password, role, display name, organisation. These passwords are public by design: demo use only.
DEMO_ACCOUNTS = [
    ("demo_admin", "Demo-Admin-2026!", "admin", "Demo Administrator", ""),
    ("demo_authority", "Demo-Authority-2026", "authority", "Demo Officer", "Demo Municipal Sanitation Department"),
    ("demo_analyst", "Demo-Analyst-2026", "analyst", "Demo Analyst", ""),
    ("demo_citizen", "Demo-Citizen-2026", "citizen", "Demo Citizen", ""),
]


def seed_synthetic(n_days: int = 240, seed: int = 42, n_sites: int = 24, now=None, reset: bool = False) -> tuple[int, int]:
    """Insert synthetic reports and votes. Returns (reports, votes). Synthetic rows never get authority responses."""
    data = generate(n_days=n_days, seed=seed, n_sites=n_sites, now=pd.Timestamp(now) if now is not None else None)
    reports, votes = data["reports"], data["votes"]
    with transaction() as conn:
        if reset:
            repo.delete_synthetic(conn)
        ids = {}
        for _, r in reports.iterrows():
            created = timeutil.to_db(r.created_at)
            resolved = timeutil.to_db(r.resolved_at) if r.resolved_at is not None and r.resolved_at == r.resolved_at else None
            rid = repo.insert_report(
                conn, public_id=report_service.new_public_id(conn), category=r.category, description=None,
                severity=int(r.severity), latitude=float(r.latitude), longitude=float(r.longitude),
                location_label=r.location_label, reporter_hash=r.reporter_hash, status=r.status,
                is_synthetic=1, created_at=created, resolved_at=resolved, resolution_source=r.resolution_source)
            repo.add_status_history(conn, rid, None, "new", "system", "Synthetic demo report", created)
            if r.status != "new":
                actor = "community" if r.resolution_source == "community" else "admin"
                repo.add_status_history(conn, rid, "new", r.status, actor, "Synthetic transition", resolved or created)
            ids[int(r.id)] = rid
        for v in votes.itertuples():
            conn.execute("INSERT OR IGNORE INTO feedback (report_id, reporter_hash, feedback_type, created_at) VALUES (?,?,?,?)",
                         (ids[int(v.report_id)], v.reporter_hash, v.feedback_type, timeutil.to_db(v.created_at)))
    return len(reports), len(votes)


def create_demo_accounts() -> list[tuple[str, str, bool]]:
    """Create any missing demo account. Returns [(username, role, created_now)]."""
    if settings.ENVIRONMENT == "production":
        raise RuntimeError("Demo accounts are never created when CLEANSPOT_ENV=production.")
    out = []
    for username, pw, role, name, org in DEMO_ACCOUNTS:
        with transaction() as conn:
            exists = users_repo.get_by_username(conn, username) is not None
        if not exists:
            auth.create_user(username, pw, role, display_name=name, organisation=org)
        out.append((username, role, not exists))
    return out


def ensure_demo_environment() -> dict:
    """Idempotent first-start setup for a public demo. Does nothing unless demo mode is on."""
    if not settings.DEMO_MODE:
        return {"demo": False}
    if settings.ENVIRONMENT == "production":
        raise RuntimeError("CLEANSPOT_DEMO cannot be combined with CLEANSPOT_ENV=production.")
    with transaction() as conn:
        has_synthetic = repo.count_synthetic(conn) > 0
    seeded = (0, 0)
    if not has_synthetic:
        seeded = seed_synthetic(n_days=settings.DEMO_DAYS, n_sites=settings.DEMO_SITES)
    accounts = create_demo_accounts()
    from analytics.pipeline import run_pipeline
    if not has_synthetic:
        run_pipeline(include_synthetic=True)          # prime the ranking so the first visitor sees it instantly
    return {"demo": True, "seeded_reports": seeded[0], "seeded_votes": seeded[1], "accounts": accounts}


def ensure_bootstrap_admin() -> str | None:
    """Create the first administrator from CLEANSPOT_ADMIN_USER / CLEANSPOT_ADMIN_PASSWORD if no administrator exists yet."""
    user, pw = settings.BOOTSTRAP_ADMIN_USER, settings.BOOTSTRAP_ADMIN_PASSWORD
    if not user or not pw:
        return None
    with transaction() as conn:
        if users_repo.count_users(conn, "admin") > 0:
            return None
    try:
        auth.create_user(user, pw, "admin", display_name=user)
    except auth.WeakPassword as exc:
        raise ValueError(f"CLEANSPOT_ADMIN_PASSWORD is not accepted: {exc}") from None
    return user


def train_demo_model() -> bool:
    """Train the recurrence model on the demo data (so the Model training tab is populated). Returns True if a model card now exists."""
    from analytics import recurrence
    if recurrence.load_card() is None:
        try:
            recurrence.train_from_db(True)
        except ValueError:
            return False
    return recurrence.load_card() is not None


def start_background_training() -> None:
    """Demo mode only: train in a background thread so the first visitor never waits for it. Failures are ignored on purpose."""
    if not settings.DEMO_MODE:
        return
    import threading

    def work():
        try:
            train_demo_model()
        except Exception:  # noqa: BLE001 - a nicety for the demo must never break the app
            pass

    threading.Thread(target=work, name="demo-model-training", daemon=True).start()
