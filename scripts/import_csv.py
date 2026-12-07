"""Import a public complaints CSV (e.g. a city's open-data 311 sanitation/waste complaints) for method validation.

Use a SEPARATE data folder so public records never mix with your community reports:

    CLEANSPOT_DATA_DIR=data_public CLEANSPOT_LAT=40.7128 CLEANSPOT_LON=-74.0060 \\
      python scripts/import_csv.py complaints.csv --created-col "Created Date" --closed-col "Closed Date" \\
        --lat-col Latitude --lon-col Longitude --since-days 365 --max-rows 15000
    CLEANSPOT_DATA_DIR=data_public python scripts/train_model.py          # trains on these REAL records
    CLEANSPOT_DATA_DIR=data_public streamlit run app.py

Check the column names in the file you download. Rows are stored as real (is_synthetic=0), status 'verified'
(official records) or 'resolved' when a closed date exists. Severity is a constant default because such data has no
severity, so severity-based results are NOT meaningful on it. Reporter ids are pseudo-ids: the 'distinct reporters'
checks do not apply either. State this clearly in your report.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from config import settings  # noqa: E402
from db.connection import transaction  # noqa: E402
from db.migrations import init_db  # noqa: E402
from db.repositories import reports as repo  # noqa: E402
from services import geo, report_service, timeutil  # noqa: E402


def load_frame(path, created_col, lat_col, lon_col, closed_col=None, since_days=None, max_rows=None) -> pd.DataFrame:
    raw = pd.read_csv(path, low_memory=False)
    for c in (created_col, lat_col, lon_col):
        if c not in raw.columns:
            raise SystemExit(f"Column '{c}' not found. Available: {list(raw.columns)[:15]} ...")
    df = pd.DataFrame({"created_at": pd.to_datetime(raw[created_col], errors="coerce"),
                       "latitude": pd.to_numeric(raw[lat_col], errors="coerce"),
                       "longitude": pd.to_numeric(raw[lon_col], errors="coerce")})
    df["resolved_at"] = pd.to_datetime(raw[closed_col], errors="coerce") if closed_col and closed_col in raw.columns else pd.NaT
    df = df.dropna(subset=["created_at", "latitude", "longitude"])
    df = df[df.apply(lambda r: geo.in_bbox(r.latitude, r.longitude, settings.BBOX), axis=1)]
    df.loc[df["resolved_at"] < df["created_at"], "resolved_at"] = pd.NaT
    if since_days:
        df = df[df["created_at"] >= df["created_at"].max() - pd.Timedelta(days=since_days)]
    df = df.sort_values("created_at")
    return df.tail(max_rows) if max_rows else df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--created-col", default="Created Date")
    ap.add_argument("--closed-col", default="Closed Date")
    ap.add_argument("--lat-col", default="Latitude")
    ap.add_argument("--lon-col", default="Longitude")
    ap.add_argument("--since-days", type=int, default=365)
    ap.add_argument("--max-rows", type=int, default=15000)
    ap.add_argument("--severity", type=int, default=2)
    a = ap.parse_args()
    df = load_frame(a.csv, a.created_col, a.lat_col, a.lon_col, a.closed_col, a.since_days, a.max_rows)
    init_db()
    now = timeutil.utcnow()
    with transaction() as conn:
        for i, r in enumerate(df.itertuples()):
            created = min(r.created_at.to_pydatetime(), now)
            closed = None if pd.isna(r.resolved_at) else min(r.resolved_at.to_pydatetime(), now)
            pseudo = "import_" + hashlib.sha256(str(i % 250).encode()).hexdigest()[:16]
            rid = repo.insert_report(
                conn, public_id=report_service.new_public_id(conn), category="garbage_accumulation",
                description="Imported public record", severity=a.severity, latitude=float(r.latitude),
                longitude=float(r.longitude), location_label=None, reporter_hash=pseudo,
                status="resolved" if closed else "verified", is_synthetic=0, created_at=timeutil.to_db(created),
                resolved_at=timeutil.to_db(closed) if closed else None, resolution_source="admin" if closed else None)
            repo.add_status_history(conn, rid, None, "new", "system", "Imported public record", timeutil.to_db(created))
    print(f"Imported {len(df)} rows into {settings.DB_PATH}")


if __name__ == "__main__":
    main()
