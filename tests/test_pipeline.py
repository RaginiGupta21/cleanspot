import pandas as pd

from analytics import pipeline, quality, trends
from analytics.synthetic import generate
from config import settings
from db.connection import transaction
from db.repositories import snapshots


def _frame():
    r = generate(seed=11)["reports"].copy()
    r["public_id"] = [f"CS-{i:06d}" for i in r["id"]]
    r["description"] = None
    r["n_photos"] = 0
    return r


def test_pipeline_ranks_open_only_and_levels_valid():
    df = _frame()
    now = pd.Timestamp(df["created_at"].max()) + pd.Timedelta(hours=1)
    locs, m = pipeline.compute(df, pd.DataFrame(columns=["report_id", "net"]), now, 75, 3)
    ranked = pipeline.locations_to_ranked(locs)
    assert set(ranked["level"]) <= {"Critical", "High", "Medium", "Low"}
    assert ranked["score"].is_monotonic_decreasing
    assert (ranked["n_open"] > 0).all()
    # rejected reports never appear in any location
    rejected = set(df.loc[df.status == "rejected", "id"])
    assert not any(set(l["member_ids"]) & rejected for l in locs)


def test_snapshot_roundtrip(tmp_db):
    from scripts.seed_demo_data import main as seed  # noqa
    import sys
    sys.argv = ["seed", "--reset"]
    seed()
    res = pipeline.run_pipeline(include_synthetic=True)
    with transaction() as conn:
        run = snapshots.latest_run(conn, True)
        ranked = snapshots.ranked_df(conn, run["id"])
        assert snapshots.latest_run(conn, False) is None       # real-data scope stays empty
    assert run["id"] == res["run_id"] and len(ranked) == len(res["ranked"])
    assert (ranked["n_authority_responses"] == 0).all()       # synthetic data never fakes authority action
    assert pipeline.ensure_snapshot(False) is None


def test_trends_guard_small_data():
    weekly = pd.DataFrame({"week": pd.date_range("2026-01-05", periods=3, freq="7D"), "reports": [1, 2, 3], "rolling_4w": [1, 1.5, 2]})
    assert trends.trend_slope(weekly) is None and trends.simple_forecast(weekly) is None


def test_trends_slope_and_forecast():
    df = _frame()
    w = trends.weekly_counts(df)
    assert len(w) >= 8 and trends.trend_slope(w) is not None and trends.simple_forecast(w) is not None


def test_quality_report_flags():
    q = quality.quality_report(_frame().assign(is_synthetic=1))
    assert {"check", "value", "status"} <= set(q["checks"].columns)
    assert quality.quality_report(_frame().iloc[0:0])["n_reports"] == 0


def test_staleness_count_ignores_rejected_reports(tmp_db, monkeypatch):
    """The 'newer reports' note on the Priority page must not count rejected reports as new."""
    import sys
    from db.repositories import reports as repo
    from scripts.seed_demo_data import main as seed
    monkeypatch.setattr(sys, "argv", ["seed"])
    seed()
    res = pipeline.run_pipeline(include_synthetic=True)
    with transaction() as conn:
        assert repo.count_active(conn, True) == res["meta"]["n_reports"]
        assert repo.count_all(conn, True) > res["meta"]["n_reports"]   # rejected exist, so count_all would mislead
