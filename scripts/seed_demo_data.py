"""Insert clearly-flagged SYNTHETIC reports for development and demos.

    python scripts/seed_demo_data.py            # add synthetic data
    python scripts/seed_demo_data.py --reset    # delete old synthetic data first

Synthetic rows have is_synthetic=1, are hidden from analytics by default, and never get authority responses.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from db.migrations import init_db  # noqa: E402
from services.demo_data import seed_synthetic  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="delete existing synthetic data first")
    ap.add_argument("--days", type=int, default=240)
    ap.add_argument("--sites", type=int, default=24)
    ap.add_argument("--anchor-date", default=None, help="YYYY-MM-DD: fix the timeline end for exactly reproducible results (default: now)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    init_db()
    n, v = seed_synthetic(n_days=args.days, seed=args.seed, n_sites=args.sites, reset=args.reset,
                          now=(pd.Timestamp(args.anchor_date + " 12:00:00") if args.anchor_date else None))
    print(f"Inserted {n} synthetic reports and {v} votes (is_synthetic=1).")


if __name__ == "__main__":
    main()
