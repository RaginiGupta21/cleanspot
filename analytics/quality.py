"""Data-quality checks: how trustworthy is the dataset behind the analytics?"""
from __future__ import annotations

import pandas as pd

from config import settings
from services import geo


def quality_report(df: pd.DataFrame) -> dict:
    n = len(df)
    if n == 0:
        return {"n_reports": 0, "checks": pd.DataFrame(columns=["check", "value", "status", "why it matters"])}
    out_bbox = int((~df.apply(lambda r: geo.in_bbox(r.latitude, r.longitude, settings.BBOX), axis=1)).sum())
    desc_missing = float((df["description"].fillna("").str.strip() == "").mean())
    with_photo = float((df["n_photos"] > 0).mean())
    verified = float((df["status"].isin(["verified", "resolved"])).mean())
    top_reporter = float(df["reporter_hash"].value_counts(normalize=True).iloc[0])
    n_reporters = int(df["reporter_hash"].nunique())
    span_days = float((df["created_at"].max() - df["created_at"].min()).days)

    def flag(ok, warn=False):
        return "OK" if ok else ("Warning" if warn else "Check")

    rows = [
        ("Reports in dataset", n, flag(n >= 100, warn=n >= 30), "Small samples make hotspots and trends unstable."),
        ("Distinct anonymous reporters", n_reporters, flag(n_reporters >= 10, warn=n_reporters >= 5), "Few reporters means one person can dominate the picture."),
        ("Largest single reporter's share", f"{top_reporter:.0%}", flag(top_reporter <= 0.25, warn=top_reporter <= 0.4), "High concentration suggests bias or spam."),
        ("Reports outside pilot area", out_bbox, flag(out_bbox == 0), "Coordinates should lie inside the configured bounding box."),
        ("Reports with a photo", f"{with_photo:.0%}", flag(with_photo >= 0.6, warn=with_photo >= 0.3), "Photos make verification possible."),
        ("Reports verified or resolved", f"{verified:.0%}", flag(verified >= 0.5, warn=verified >= 0.25), "Unverified reports carry less confidence."),
        ("Reports without description", f"{desc_missing:.0%}", flag(desc_missing <= 0.5, warn=True), "Descriptions help moderators."),
        ("Collection window (days)", int(span_days), flag(span_days >= 56, warn=span_days >= 14), "Trends need several weeks of data."),
    ]
    checks = pd.DataFrame(rows, columns=["check", "value", "status", "why it matters"])
    checks["value"] = checks["value"].astype(str)
    return {"n_reports": n, "checks": checks}
