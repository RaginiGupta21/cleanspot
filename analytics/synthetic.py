"""Realistic SYNTHETIC data with known, dynamic hotspots (for development and validation).

Why "dynamic"? Real waste hotspots are not static piles. They behave like this, and so does the generator:
  * chronic sites keep producing reports; emerging sites ramp up; fading sites calm down; sporadic sites flicker
  * a clean-up resolves most open reports at a site and suppresses new reports for a week
  * severity creeps up the longer a pile stays uncleared
  * weekends get more reports; evening/morning peaks; a few reporters submit most reports
  * some areas report more than others (reporting bias), so volume is not the same as waste

Everything here is synthetic. It is stored with is_synthetic=1 and excluded from real analytics by default.
Results on it demonstrate that the METHOD works; they do not prove real-world accuracy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import settings
from services import timeutil

CATEGORY_MIX = ["garbage_accumulation", "overflowing_bin", "illegal_dumping", "other"]
_KIND_CYCLE = ["chronic", "emerging", "fading", "sporadic", "chronic", "emerging", "fading", "sporadic", "chronic", "sporadic"]
SITE_NAMES_BASE = ["Central Market", "Bus Stand", "Canal Road", "School Gate", "Old Colony Park", "Railway Crossing",
              "Temple Lane", "Hospital Road", "Ring Road Bend", "Vegetable Mandi", "Stadium Gate", "Metro Exit 2",
              "River Ghat", "Industrial Lane", "Fish Market", "Tank Road", "Cinema Chowk", "Housing Block C", "Park Entrance",
                   "Truck Stand", "Night Market", "Bridge Underpass", "College Gate", "Clinic Lane", "Taxi Stand", "Dairy Colony"]


def _offset(center, dx_m, dy_m):
    lat, lon = center
    return lat + dy_m / 111_320.0, lon + dx_m / (111_320.0 * np.cos(np.radians(lat)))


def _rate(kind: str, frac: float) -> float:
    return {"chronic": 0.30, "emerging": 0.02 + 0.30 * frac ** 2, "fading": 0.01 + 0.30 * (1 - frac) ** 1.5,
            "sporadic": 0.05}[kind]


def _hour_probs():
    h = np.arange(24)
    p = 0.2 + np.exp(-((h - 8.5) ** 2) / 6) + 0.8 * np.exp(-((h - 18.5) ** 2) / 8)
    return p / p.sum()


REFERENCE_NOW = pd.Timestamp("2026-06-30 12:00:00")   # fixed anchor used for every reproducible evaluation in the docs


def generate(n_days: int = 240, seed: int = 42, center=None, n_noise: int = 120, n_reporters: int = 60, n_sites: int = 24,
             now=None) -> dict:
    """`now` anchors the timeline. None = the current time (demo data looks fresh); pass REFERENCE_NOW for exactly reproducible results."""
    rng = np.random.default_rng(seed)
    center = center or settings.MAP_CENTER
    now = pd.Timestamp(now) if now is not None else pd.Timestamp(timeutil.utcnow())
    now = now.replace(second=0, microsecond=0, nanosecond=0)
    start = (now - pd.Timedelta(days=n_days)).normalize()
    hour_p = _hour_probs()
    rep_w = 1.0 / (np.arange(n_reporters) + 1) ** 0.8          # a few prolific reporters
    rep_w /= rep_w.sum()
    reporters = [f"synthetic_{i:03d}" for i in range(n_reporters)]

    # ---- sites (well separated)
    sites, tries = [], 0
    kinds = [_KIND_CYCLE[i % len(_KIND_CYCLE)] for i in range(n_sites)]
    names = [SITE_NAMES_BASE[i % len(SITE_NAMES_BASE)] + ("" if i < len(SITE_NAMES_BASE) else f" {i // len(SITE_NAMES_BASE) + 1}") for i in range(n_sites)]
    while len(sites) < n_sites and tries < 4000:
        tries += 1
        dx, dy = rng.uniform(-3500, 3500, 2)
        if all(np.hypot(dx - s["dx"], dy - s["dy"]) > 300 for s in sites):
            k = len(sites)
            gap = rng.uniform(18, 40)
            first = rng.uniform(5, gap)
            cleanups = list(np.arange(first, n_days, gap) + rng.normal(0, 3, size=len(np.arange(first, n_days, gap))))
            sites.append(dict(dx=dx, dy=dy, kind=kinds[k], name=names[k], base_sev=rng.uniform(1.8, 3.3),
                              mult=float(rng.choice([0.7, 1.0, 1.5])), cleanups=sorted(c for c in cleanups if 0 < c < n_days - 1),
                              pos=_offset(center, dx, dy)))
    rows, open_by_site = [], {k: [] for k in range(len(sites))}

    def make_time(day: int) -> pd.Timestamp:
        h = int(rng.choice(24, p=hour_p))
        t = start + pd.Timedelta(days=day, hours=h, minutes=int(rng.integers(0, 60))) - pd.Timedelta(minutes=settings.LOCAL_UTC_OFFSET_MIN)
        return min(t, now - pd.Timedelta(minutes=5))

    def new_report(site_idx, lat, lon, day, label, sev_mean):
        t = make_time(day)
        r = dict(category=str(rng.choice(CATEGORY_MIX, p=[0.45, 0.30, 0.18, 0.07])),
                 severity=int(np.clip(round(rng.normal(sev_mean, 0.7)), 1, 4)), latitude=lat, longitude=lon,
                 location_label=label, status="rejected" if rng.random() < 0.03 else "new", resolution_source=None,
                 reporter_hash=str(rng.choice(reporters, p=rep_w)), created_at=t, resolved_at=None, true_hotspot=site_idx)
        rows.append(r)
        return r

    last_cleanup = {k: -999.0 for k in range(len(sites))}
    for day in range(n_days):
        dow = (start + pd.Timedelta(days=day)).dayofweek
        dow_factor = 1.3 if dow >= 5 else 1.0
        for k, s in enumerate(sites):
            for c in [c for c in s["cleanups"] if day <= c < day + 1]:       # a clean-up happens today
                cleanup_t = make_time(day) + pd.Timedelta(hours=3)
                cleanup_t = min(cleanup_t, now - pd.Timedelta(minutes=1))
                for r in open_by_site[k]:
                    if rng.random() < 0.9 and r["created_at"] < cleanup_t:
                        r["status"], r["resolved_at"] = "resolved", cleanup_t
                        r["resolution_source"] = "community" if rng.random() < 0.55 else "admin"
                open_by_site[k] = [r for r in open_by_site[k] if r["status"] != "resolved"]
                last_cleanup[k] = day
            since = day - last_cleanup[k]
            lam = _rate(s["kind"], day / n_days) * dow_factor * s["mult"] * (0.3 if since < 7 else 1.0)
            for _ in range(rng.poisson(lam)):
                lat, lon = _offset(s["pos"], rng.normal(0, 22), rng.normal(0, 22))
                sev_mean = s["base_sev"] + 0.03 * min(since if since < 900 else 40, 40)
                r = new_report(k, lat, lon, day, s["name"], sev_mean)
                if r["status"] != "rejected":
                    open_by_site[k].append(r)
    for _ in range(n_noise):                                                 # scattered one-offs
        lat, lon = _offset(center, rng.uniform(-3000, 3000), rng.uniform(-3000, 3000))
        r = new_report(-1, lat, lon, int(rng.integers(0, n_days)), None, 2.2)
        if r["status"] == "new" and rng.random() < 0.5:
            r["status"], r["resolved_at"] = "resolved", min(r["created_at"] + pd.Timedelta(days=float(rng.exponential(6))), now)
            r["resolution_source"] = "community" if rng.random() < 0.5 else "admin"
    for r in rows:
        if r["status"] == "new" and rng.random() < 0.4:
            r["status"] = "verified"

    reports = pd.DataFrame(rows).sort_values("created_at").reset_index(drop=True)
    reports.insert(0, "id", np.arange(1, len(reports) + 1))
    vrows = []
    for r in reports.itertuples():
        if r.status == "rejected":
            continue
        end = r.resolved_at if r.resolved_at is not None and r.resolved_at == r.resolved_at else now
        for _ in range(rng.poisson(0.9 if r.true_hotspot >= 0 else 0.25)):
            vt = r.created_at + pd.Timedelta(hours=float(rng.exponential(36)))
            if vt < end:
                v = str(rng.choice(["still_there", "also_seen", "not_an_issue"], p=[.45, .45, .10]))
                vrows.append(dict(report_id=r.id, reporter_hash=str(rng.choice(reporters, p=rep_w)), feedback_type=v, created_at=vt))
        if r.status == "resolved" and r.resolution_source == "community":
            for j in range(settings.COMMUNITY_RESOLVE_VOTES):
                vrows.append(dict(report_id=r.id, reporter_hash=f"synthetic_c{j:02d}", feedback_type="looks_cleaned",
                                  created_at=r.resolved_at - pd.Timedelta(minutes=10 * (j + 1))))
    votes = pd.DataFrame(vrows, columns=["report_id", "reporter_hash", "feedback_type", "created_at"])
    owner = reports.set_index("id")["reporter_hash"]
    votes = votes[votes["reporter_hash"] != votes["report_id"].map(owner)]
    votes = votes.drop_duplicates(["report_id", "reporter_hash"]).reset_index(drop=True)
    votes["value"] = np.where(votes["feedback_type"].isin(["still_there", "also_seen"]), 1, -1)
    counts = reports[reports.true_hotspot >= 0].groupby("true_hotspot").size()
    centers = [sites[int(k)]["pos"] for k, n in counts.items() if n >= 12]   # sites big enough to be detectable
    return dict(reports=reports, votes=votes, centers=centers, sites=sites)
