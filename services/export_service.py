"""Anonymised dataset export. Never includes reporter hashes, photo hashes or file names."""
from __future__ import annotations

import pandas as pd

from config import settings
from db.connection import transaction
from db.repositories import feedback as fb_repo
from db.repositories import reports as repo
from services import privacy


def export_public_df(include_synthetic: bool = False, include_description: bool = False) -> pd.DataFrame:
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic)
        net = fb_repo.net_by_report_df(conn, include_synthetic)
    df = df.merge(net, how="left", left_on="id", right_on="report_id")
    df["net"] = df["net"].fillna(0).astype(int)
    df["n_votes"] = df["n_votes"].fillna(0).astype(int)
    df["latitude"] = df["latitude"].map(privacy.round_coord)
    df["longitude"] = df["longitude"].map(privacy.round_coord)
    cols = ["public_id", "category", "severity", "latitude", "longitude", "status", "resolution_source",
            "created_at", "resolved_at", "n_photos", "net", "n_votes", "is_synthetic"]
    if include_description:
        df["description"] = df["description"].map(privacy.redact_pii)
        cols.insert(3, "description")
    return df[cols]


def write_csv(include_synthetic=False, include_description=False) -> str:
    settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = settings.EXPORT_DIR / "cleanspot_public_export.csv"
    export_public_df(include_synthetic, include_description).to_csv(out, index=False)
    return str(out)
