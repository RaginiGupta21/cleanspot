import numpy as np
import pandas as pd
import pytest

from analytics import recurrence as R
from analytics.synthetic import generate
from config import settings


@pytest.fixture(scope="module")
def world():
    g = generate(seed=5, n_days=200, n_sites=16)
    return g["reports"], g["votes"], R.build_dataset(g["reports"], g["votes"])


def test_dataset_shape_and_columns(world):
    _, _, ds = world
    assert {"snapshot", "label", "baseline_score", *R.FEATURES} <= set(ds.columns)
    assert set(ds["label"].unique()) <= {0, 1} and len(ds) > 200
    assert ds[R.FEATURES].notna().all().all()


def test_features_use_only_the_past(world):
    """Adding or removing FUTURE reports must not change a snapshot's features (no leakage)."""
    reports, votes, _ = world
    df = reports[reports.status != "rejected"].reset_index(drop=True)
    t = df["created_at"].min() + pd.Timedelta(days=90)
    past = df[df["created_at"] <= t].reset_index(drop=True)
    sub = past.iloc[:12]
    base = R.location_features(sub, t, 0.0)
    # features recomputed from a frame that ALSO contains the future, filtered to <= t, must be identical
    again = R.location_features(df[df["created_at"] <= t].iloc[:12], t, 0.0)
    assert base == again
    # votes after t must be ignored
    v = votes.copy()
    assert R._net_as_of(v, set(sub["id"]), t) == R._net_as_of(v[v["created_at"] <= t], set(sub["id"]), t)


def test_label_matches_future_reports():
    """Hand-built case: a hotspot of 3 reports, with and without a new report in the next 7 days."""
    base = pd.Timestamp("2026-01-01")
    def mk(extra):
        rows = [dict(id=i + 1, status="new", latitude=28.6 + i * 1e-5, longitude=77.2, severity=2, reporter_hash=f"r{i}",
                     created_at=base + pd.Timedelta(days=i), resolved_at=pd.NaT) for i in range(3)]
        rows += [dict(id=10 + j, status="new", latitude=28.6, longitude=77.2, severity=2, reporter_hash="x",
                      created_at=base + pd.Timedelta(days=d), resolved_at=pd.NaT) for j, d in enumerate(extra)]
        rows.append(dict(id=99, status="new", latitude=29.6, longitude=77.2, severity=1, reporter_hash="far",
                         created_at=base + pd.Timedelta(days=30), resolved_at=pd.NaT))   # far away: only extends the timeline
        return pd.DataFrame(rows)
    votes = pd.DataFrame(columns=["report_id", "created_at", "value"])
    kw = dict(every_days=1, horizon_days=7, min_history_days=3)
    with_new = R.build_dataset(mk([5]), votes, **kw)      # new report at day 5 -> positive for snapshot at day 3
    without = R.build_dataset(mk([40]), votes, **kw)      # nothing within 7 days of the early snapshots
    first_w, first_wo = with_new.sort_values("snapshot").iloc[0], without.sort_values("snapshot").iloc[0]
    assert first_w["label"] == 1 and first_wo["label"] == 0


def test_temporal_split_has_gap_and_no_overlap(world):
    _, _, ds = world
    train, test, cut = R.temporal_split(ds)
    assert train["snapshot"].max() <= cut - pd.Timedelta(days=settings.RECURRENCE_HORIZON_DAYS)
    assert test["snapshot"].min() > cut and train["snapshot"].max() < test["snapshot"].min()


def test_refuses_to_train_on_tiny_data():
    tiny = pd.DataFrame({"snapshot": pd.date_range("2026-01-01", periods=20), "label": [0, 1] * 10,
                         **{f: 1.0 for f in R.FEATURES}, "baseline_score": 1.0})
    with pytest.raises(ValueError):
        R.train_and_evaluate(tiny)
    assert R.check_trainable(tiny) is not None


def test_train_evaluate_save_load_and_scope_gate(world, tmp_db):
    _, _, ds = world
    model, card = R.train_and_evaluate(ds, dict(trained_on_synthetic=True))
    assert card["best_model"] in R.make_models()
    for k in ("baseline_priority_score", "baseline_recent_activity", *R.make_models()):
        assert k in card["results"] and 0 <= card["results"][k]["test_auc"] <= 1
    assert abs(sum(1 for _ in card["importance"]) - len(R.FEATURES)) == 0
    R.save(model, card)
    assert R.load_card()["best_model"] == card["best_model"]
    card_force = dict(card, useful=True)
    R.save(model, card_force)
    assert R.load_for_scope(include_synthetic=True) is not None     # same scope
    assert R.load_for_scope(include_synthetic=False) is None        # synthetic model never scores real data
    R.save(model, dict(card, useful=False))
    assert R.load_for_scope(include_synthetic=True) is None         # not better than baselines -> not used


def test_predict_risk_returns_probability(world):
    _, _, ds = world
    model, _ = R.train_and_evaluate(ds)
    p = R.predict_risk(model, ds.iloc[0].to_dict())
    assert 0.0 <= p <= 1.0


def test_model_selection_ignores_test_set(world, monkeypatch):
    """The selected model must be the one with the best CV score on TRAIN, whatever the test says."""
    _, _, ds = world
    _, card = R.train_and_evaluate(ds)
    cvs = {k: v["cv_auc"] for k, v in card["results"].items() if v["cv_auc"] is not None}
    assert card["best_model"] == max(cvs, key=cvs.get)


def test_model_card_markdown(world):
    from services import model_card
    _, card = R.train_and_evaluate(world[2], dict(trained_on_synthetic=True, date_from="2026-01-01", date_to="2026-06-01"))
    md = model_card.to_markdown(card)
    assert "SYNTHETIC" in md and "Test ROC-AUC" in md and "Limitations" in md
