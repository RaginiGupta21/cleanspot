"""Analytics snapshots: every run of hotspots + priorities is stored (reproducible, auditable)."""
from __future__ import annotations

import json

import pandas as pd

from config import settings


def save_run(conn, meta: dict, locations: list[dict]) -> int:
    run_id = conn.execute(
        "INSERT INTO analytics_runs (algorithm, params_json, n_reports, n_clusters, noise_ratio, silhouette,"
        " include_synthetic) VALUES (?,?,?,?,?,?,?)",
        (meta["algorithm"], json.dumps(meta["params"]), meta["n_reports"], meta["n_clusters"],
         meta["noise_ratio"], meta["silhouette"], int(meta["include_synthetic"]))).lastrowid
    for loc in locations:
        hid = conn.execute(
            "INSERT INTO hotspots (run_id, cluster_label, label, centroid_lat, centroid_lon, radius_m, n_reports,"
            " n_open, n_reporters, trend, recurrence_risk) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, loc["cluster_label"], loc["label"], loc["centroid_lat"], loc["centroid_lon"], loc["radius_m"],
             loc["n_reports"], loc["n_open"], loc["n_reporters"], loc["trend"], loc.get("recurrence_risk"))).lastrowid
        conn.executemany("INSERT INTO hotspot_members (hotspot_id, report_id) VALUES (?,?)",
                         [(hid, int(rid)) for rid in loc["member_ids"]])
        p = loc.get("priority")
        if p:
            conn.execute(
                "INSERT INTO priority_scores (hotspot_id, score, level, severity_c, frequency_c, recency_c,"
                " feedback_c, confidence, explanation) VALUES (?,?,?,?,?,?,?,?,?)",
                (hid, p["score"], p["level"], p["severity_c"], p["frequency_c"], p["recency_c"],
                 p["feedback_c"], p["confidence"], p["explanation"]))
    _prune(conn, int(meta["include_synthetic"]))
    return run_id


def _prune(conn, include_synthetic: int):
    conn.execute("DELETE FROM analytics_runs WHERE include_synthetic=? AND id NOT IN ("
                 "SELECT id FROM analytics_runs WHERE include_synthetic=? ORDER BY id DESC LIMIT ?)",
                 (include_synthetic, include_synthetic, settings.KEEP_RUNS))


def latest_run(conn, include_synthetic: bool = False):
    return conn.execute("SELECT * FROM analytics_runs WHERE include_synthetic=? ORDER BY id DESC LIMIT 1",
                        (int(include_synthetic),)).fetchone()


def ranked_df(conn, run_id: int) -> pd.DataFrame:
    sql = """
      SELECT h.id AS hotspot_id, h.cluster_label, h.label, h.centroid_lat, h.centroid_lon, h.radius_m,
             h.n_reports, h.n_open, h.n_reporters, h.trend, h.recurrence_risk,
             p.score, p.level, p.severity_c, p.frequency_c, p.recency_c, p.feedback_c,
             p.confidence, p.explanation,
             (SELECT COUNT(*) FROM authority_responses a JOIN hotspot_members m ON m.report_id = a.report_id
               WHERE m.hotspot_id = h.id) AS n_authority_responses,
             (SELECT group_concat(r.public_id, ', ') FROM hotspot_members m JOIN reports r ON r.id = m.report_id
               WHERE m.hotspot_id = h.id AND r.status IN ('new','verified')) AS report_ids
      FROM hotspots h JOIN priority_scores p ON p.hotspot_id = h.id
      WHERE h.run_id = ? ORDER BY p.score DESC
    """
    return pd.read_sql_query(sql, conn, params=(run_id,))


def hotspots_df(conn, run_id: int) -> pd.DataFrame:
    return pd.read_sql_query("SELECT * FROM hotspots WHERE run_id=?", conn, params=(run_id,))
