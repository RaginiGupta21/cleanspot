"""SQL for community feedback (one changeable vote per anonymous reporter per report)."""
from __future__ import annotations

import pandas as pd


def upsert_vote(conn, report_id: int, reporter_hash: str, feedback_type: str):
    conn.execute(
        "INSERT INTO feedback (report_id, reporter_hash, feedback_type) VALUES (?,?,?) "
        "ON CONFLICT(report_id, reporter_hash) DO UPDATE SET feedback_type=excluded.feedback_type, "
        "created_at=datetime('now')", (report_id, reporter_hash, feedback_type))


def get_vote(conn, report_id: int, reporter_hash: str):
    r = conn.execute("SELECT feedback_type FROM feedback WHERE report_id=? AND reporter_hash=?",
                     (report_id, reporter_hash)).fetchone()
    return r["feedback_type"] if r else None


def vote_counts(conn, report_id: int) -> dict:
    rows = conn.execute("SELECT feedback_type, COUNT(*) n FROM feedback WHERE report_id=? GROUP BY feedback_type",
                        (report_id,)).fetchall()
    return {r["feedback_type"]: r["n"] for r in rows}


def net_by_report_df(conn, include_synthetic: bool = False) -> pd.DataFrame:
    """Net confirmations per report: still_there/also_seen = +1, looks_cleaned/not_an_issue = -1."""
    sql = """
      SELECT f.report_id,
             SUM(CASE WHEN f.feedback_type IN ('still_there','also_seen') THEN 1 ELSE -1 END) AS net,
             COUNT(*) AS n_votes
      FROM feedback f JOIN reports r ON r.id = f.report_id
      WHERE (:syn = 1 OR r.is_synthetic = 0) GROUP BY f.report_id
    """
    return pd.read_sql_query(sql, conn, params={"syn": int(include_synthetic)})


def fetch_votes_df(conn, include_synthetic: bool = False) -> pd.DataFrame:
    """Every vote with its timestamp and +1/-1 value (needed to rebuild feedback 'as of' a past date)."""
    sql = """
      SELECT f.report_id, f.feedback_type, f.created_at,
             CASE WHEN f.feedback_type IN ('still_there','also_seen') THEN 1 ELSE -1 END AS value
      FROM feedback f JOIN reports r ON r.id = f.report_id WHERE (:syn = 1 OR r.is_synthetic = 0)
    """
    df = pd.read_sql_query(sql, conn, params={"syn": int(include_synthetic)})
    df["created_at"] = pd.to_datetime(df["created_at"])
    return df
