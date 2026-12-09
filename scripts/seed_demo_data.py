"""Insert clearly-flagged SYNTHETIC reports for development and demos.

    python scripts/seed_demo_data.py            # add synthetic data
    python scripts/seed_demo_data.py --reset    # delete old synthetic data first

Synthetic rows have is_synthetic=1, are hidden from analytics by default, and never get
authority responses.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from analytics.synthetic import generate  # noqa: E402
from db.connection import transaction  # noqa: E402
from db.migrations import init_db  # noqa: E402
from db.repositories import reports as repo  # noqa: E402
from services import report_service, timeutil  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="delete existing synthetic data first")
    ap.add_argument("--days", type=int, default=240)
    ap.add_argument("--sites", type=int, default=24)
    ap.add_argument("--anchor-date", default=None, help="YYYY-MM-DD: fix the timeline end for exactly reproducible results (default: now)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    init_db()
    data = generate(n_days=args.days, seed=args.seed, n_sites=args.sites,
                    now=(pd.Timestamp(args.anchor_date + " 12:00:00") if args.anchor_date else None))
    reports, votes = data["reports"], data["votes"]
    with transaction() as conn:
        if args.reset:
            repo.delete_synthetic(conn)
        ids = {}
        for i, r in reports.iterrows():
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
    print(f"Inserted {len(reports)} synthetic reports and {len(votes)} votes (is_synthetic=1).")


if __name__ == "__main__":
    main()
