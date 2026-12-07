"""Recompute hotspots + priorities and store a snapshot.

    python scripts/run_analytics.py [--synthetic] [--eps 75] [--min-samples 3]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analytics.pipeline import run_pipeline  # noqa: E402
from config import settings  # noqa: E402
from db.migrations import init_db  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true", help="include synthetic demo data")
    ap.add_argument("--eps", type=float, default=settings.DBSCAN_EPS_M)
    ap.add_argument("--min-samples", type=int, default=settings.DBSCAN_MIN_SAMPLES)
    a = ap.parse_args()
    init_db()
    res = run_pipeline(a.synthetic, a.eps, a.min_samples)
    m = res["meta"]
    print(f"Run {res['run_id']}: {m['n_reports']} reports, {m['n_clusters']} clusters, noise {m['noise_ratio']:.0%}")
    print(res["ranked"][["label", "score", "level", "confidence", "n_open"]].head(10).to_string(index=False))


if __name__ == "__main__":
    main()
