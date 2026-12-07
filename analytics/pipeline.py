"""End-to-end analytics run: load -> cluster -> score -> store snapshot.

Clusters every non-rejected report (so chronic hotspots stay visible), but scores a location
using its OPEN reports only. Locations with no open reports are stored but not ranked.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from analytics import hotspots, priority, recurrence, trends
from config import settings
from db.connection import transaction
from db.repositories import feedback as fb_repo
from db.repositories import reports as repo
from db.repositories import snapshots
from services import timeutil


def _label(sub: pd.DataFrame, lat: float, lon: float) -> str:
    labels = sub["location_label"].dropna().astype(str).str.strip()
    labels = labels[labels != ""]
    return labels.mode().iloc[0] if len(labels) else f"{lat:.4f}, {lon:.4f}"


def compute(df: pd.DataFrame, net: pd.DataFrame, now: pd.Timestamp, eps_m: float, min_samples: int,
            weights: dict | None = None, risk_model=None) -> tuple[list[dict], dict]:
    """Pure function (no database): returns (locations, metrics). Easy to unit-test."""
    df = df[df["status"] != "rejected"].reset_index(drop=True)
    if df.empty:
        return [], dict(n_clusters=0, noise_ratio=0.0, silhouette=None)
    labels = hotspots.detect(df, eps_m, min_samples)
    m = hotspots.metrics(df, labels)
    net_map = dict(zip(net["report_id"], net["net"])) if len(net) else {}
    locations = []
    for g in hotspots.group_locations(df, labels):
        sub = df.iloc[g["idx"]]
        open_sub = sub[sub["status"].isin(settings.OPEN_STATUSES)]
        loc = dict(
            cluster_label=g["cluster_label"], centroid_lat=g["centroid_lat"], centroid_lon=g["centroid_lon"],
            radius_m=g["radius_m"], n_reports=len(sub), n_open=len(open_sub),
            n_reporters=int(open_sub["reporter_hash"].nunique()),
            label=_label(sub, g["centroid_lat"], g["centroid_lon"]),
            trend=trends.velocity_label(sub["created_at"], now),
            member_ids=[int(i) for i in sub["id"]], priority=None, recurrence_risk=None,
        )
        if len(open_sub):
            ages = ((now - open_sub["created_at"]).dt.total_seconds() / 86400).clip(lower=0)
            net_total = float(sum(net_map.get(int(i), 0) for i in open_sub["id"]))
            loc["priority"] = priority.score_location(
                open_sub["severity"].to_numpy(), ages.to_numpy(), net_total, loc["n_reporters"],
                int((open_sub["status"] == "verified").sum()), weights)
        if risk_model is not None and len(open_sub):
            net_all = float(sum(net_map.get(int(i), 0) for i in sub["id"]))
            loc["recurrence_risk"] = recurrence.predict_risk(risk_model, recurrence.location_features(sub, now, net_all))
        locations.append(loc)
    return locations, m


def locations_to_ranked(locations: list[dict]) -> pd.DataFrame:
    rows = []
    for loc in locations:
        if loc["priority"]:
            rows.append({**{k: v for k, v in loc.items() if k not in ("priority", "member_ids")}, **loc["priority"]})
    cols = ["label", "score", "level", "confidence", "n_open", "n_reporters", "trend", "severity_c", "frequency_c",
            "recency_c", "feedback_c", "recurrence_risk", "centroid_lat", "centroid_lon", "radius_m", "explanation", "cluster_label"]
    out = pd.DataFrame(rows, columns=cols)
    return out.sort_values("score", ascending=False).reset_index(drop=True)


def run_pipeline(include_synthetic: bool = False, eps_m: float = settings.DBSCAN_EPS_M,
                 min_samples: int = settings.DBSCAN_MIN_SAMPLES, persist: bool = True) -> dict:
    now = pd.Timestamp(timeutil.utcnow())
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic)
        net = fb_repo.net_by_report_df(conn, include_synthetic)
    risk_model = recurrence.load_for_scope(include_synthetic)
    locations, m = compute(df, net, now, eps_m, min_samples, risk_model=risk_model)
    meta = dict(algorithm="DBSCAN(haversine)", params=dict(eps_m=eps_m, min_samples=min_samples,
                                                           weights=settings.WEIGHTS),
                n_reports=int((df["status"] != "rejected").sum()), include_synthetic=include_synthetic,
                risk_model_used=risk_model is not None, **m)
    run_id = None
    if persist:
        with transaction() as conn:
            run_id = snapshots.save_run(conn, meta, locations)
    return dict(run_id=run_id, meta=meta, locations=locations, ranked=locations_to_ranked(locations))


def ensure_snapshot(include_synthetic: bool = False) -> int | None:
    """Return the latest run id, creating one if none exists yet."""
    with transaction() as conn:
        run = snapshots.latest_run(conn, include_synthetic)
        total = repo.count_all(conn, include_synthetic)
    if run:
        return run["id"]
    if total == 0:
        return None
    return run_pipeline(include_synthetic)["run_id"]
