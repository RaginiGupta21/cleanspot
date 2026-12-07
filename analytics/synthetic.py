"""Synthetic data with KNOWN planted hotspots, for development and for validating DBSCAN.

Everything generated here is flagged is_synthetic=1 when stored and excluded from real analytics.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import settings
from services import timeutil

# (dx_m, dy_m, n_reports, name, severity_mean, recent_bias)  recent_bias<1 => skews recent
PLANTED = [
    (0, 0, 42, "Central Market", 3.0, 0.6),
    (900, 400, 28, "Bus Stand", 2.6, 0.9),
    (-700, 600, 22, "Canal Road", 3.3, 0.5),
    (300, -1100, 16, "School Gate", 2.0, 1.4),
    (-1200, -500, 11, "Old Colony Park", 1.8, 1.8),
]
CATEGORY_MIX = ["garbage_accumulation", "overflowing_bin", "illegal_dumping", "other"]


def _offset(center, dx_m, dy_m):
    lat, lon = center
    return lat + dy_m / 111_320.0, lon + dx_m / (111_320.0 * np.cos(np.radians(lat)))


def generate(n_days: int = 120, seed: int = 42, center=None, n_noise: int = 60, n_reporters: int = 40) -> dict:
    rng = np.random.default_rng(seed)
    center = center or settings.MAP_CENTER
    now = timeutil.utcnow()
    reporters = [f"synthetic_{i:03d}" for i in range(n_reporters)]
    rows, centers = [], []
    specs = [(dx, dy, n, name, sm, rb, 25.0, k) for k, (dx, dy, n, name, sm, rb) in enumerate(PLANTED)]
    specs.append((0, 0, n_noise, "", 2.2, 1.0, 1800.0, -1))
    for dx, dy, n, name, sev_mean, rb, spread, tag in specs:
        c_lat, c_lon = _offset(center, dx, dy)
        if tag >= 0:
            centers.append((c_lat, c_lon))
        for _ in range(n):
            if tag >= 0:
                lat, lon = _offset((c_lat, c_lon), rng.normal(0, spread), rng.normal(0, spread))
            else:
                lat, lon = _offset(center, rng.uniform(-spread, spread), rng.uniform(-spread, spread))
            age = n_days * rng.beta(1.0, 1.0 + rb * 1.5)
            hour_local = int(rng.choice(24, p=_hour_probs()))
            ts = now - pd.Timedelta(days=float(age))
            ts = ts.replace(hour=0, minute=0, second=0, microsecond=0) + pd.Timedelta(
                hours=hour_local, minutes=int(rng.integers(0, 60))) - pd.Timedelta(minutes=settings.LOCAL_UTC_OFFSET_MIN)
            ts = min(ts, now - pd.Timedelta(minutes=5))
            sev = int(np.clip(round(rng.normal(sev_mean, 0.8)), 1, 4))
            age_frac = age / n_days
            status, source, resolved_at = "new", None, None
            if rng.random() < 0.04:
                status = "rejected"
            elif rng.random() < min(0.75, age_frac * 0.9):
                status = "resolved"
                source = "community" if rng.random() < 0.6 else "admin"
                resolved_at = min(ts + pd.Timedelta(days=float(rng.exponential(6))), now)
            elif rng.random() < 0.4:
                status = "verified"
            rows.append(dict(
                category=str(rng.choice(CATEGORY_MIX, p=[0.45, 0.30, 0.18, 0.07])), severity=sev,
                latitude=lat, longitude=lon, location_label=name or None, status=status,
                resolution_source=source, reporter_hash=str(rng.choice(reporters)),
                created_at=ts, resolved_at=resolved_at, true_hotspot=tag))
    reports = pd.DataFrame(rows)
    votes = []
    for i, r in reports.iterrows():
        if r.status in ("new", "verified"):
            for _ in range(rng.poisson(1.4 if r.true_hotspot >= 0 else 0.3)):
                v = str(rng.choice(["still_there", "also_seen", "looks_cleaned", "not_an_issue"], p=[.4, .4, .12, .08]))
                votes.append(dict(report_idx=i, reporter_hash=str(rng.choice(reporters)), feedback_type=v))
    votes = pd.DataFrame(votes).drop_duplicates(["report_idx", "reporter_hash"]) if votes else pd.DataFrame(
        columns=["report_idx", "reporter_hash", "feedback_type"])
    votes = votes.merge(reports[["reporter_hash"]].rename(columns={"reporter_hash": "owner"}),
                        left_on="report_idx", right_index=True)
    votes = votes[votes["reporter_hash"] != votes["owner"]].drop(columns="owner")
    return dict(reports=reports, votes=votes, centers=centers)


def _hour_probs():
    h = np.arange(24)
    p = 0.2 + np.exp(-((h - 8.5) ** 2) / 6) + 0.8 * np.exp(-((h - 18.5) ** 2) / 8)
    return p / p.sum()
