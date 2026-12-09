"""Recurrence-risk model: will a NEW report appear near this hotspot in the next H days?

This is the supervised-learning part of CleanSpot. The label comes from the data itself (what happened
next), so no hand-labelling is needed.

Honest ML design, step by step:
  1. Build snapshots: every 7 days, cluster ONLY the reports that existed on that day.     (no future leakage)
  2. For each hotspot compute features from the past only (counts, severity, recency, feedback as of that day).
  3. Label = 1 if any new report appears within the hotspot's radius in the next H days.
  4. Split by TIME, with a gap of H days between train and test (random splits would leak the future).
  5. Compare simple baselines (including the priority score!) with Logistic Regression and Gradient Boosting.
  6. Choose the model by cross-validation on TRAIN only, evaluate once on the untouched TEST period.
  7. Report ROC-AUC, average precision, Brier score, calibration and permutation importance.
  8. Save a model card. The UI only shows predictions if the model beats chance AND the best baseline by a clear margin
   (0.03 AUC, because seed-to-seed noise is larger than small gaps), and matches the data scope.
"""
from __future__ import annotations

import json
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from analytics import hotspots, priority
from config import settings
from services.geo import haversine_m

FEATURES = ["n_total", "n_open", "n_reporters", "mean_sev", "max_sev", "n_last7", "n_last14", "n_prev14", "n_last28",
            "rate_per_day", "days_since_last", "days_since_resolved", "mean_open_age", "net_feedback", "share_resolved"]
FEATURE_HELP = {
    "n_total": "all reports ever made at this hotspot", "n_open": "reports still open",
    "n_reporters": "distinct anonymous reporters", "mean_sev": "mean severity of open reports",
    "max_sev": "max severity of open reports", "n_last7": "new reports in the last 7 days",
    "n_last14": "new reports in the last 14 days", "n_prev14": "new reports 14-28 days ago",
    "n_last28": "new reports in the last 28 days", "rate_per_day": "average reports per day since the first report",
    "days_since_resolved": "days since a report here was last resolved (365 = never)",
    "days_since_last": "days since the latest report", "mean_open_age": "mean age (days) of open reports",
    "net_feedback": "community confirmations minus denials", "share_resolved": "share of reports already resolved"}


# ------------------------------------------------------------------ features
def location_features(sub: pd.DataFrame, now: pd.Timestamp, net_total: float) -> dict:
    """Features for ONE hotspot as of `now`. `sub` must only contain reports created <= now."""
    age = (now - sub["created_at"]).dt.total_seconds() / 86400
    is_open = sub["resolved_at"].isna() | (sub["resolved_at"] > now)
    o, ages_o = sub[is_open], age[is_open]
    score = priority.score_location(o["severity"].to_numpy(), ages_o.to_numpy(), net_total,
                                    o["reporter_hash"].nunique(), 0)["score"] if len(o) else 0.0
    return dict(
        n_total=len(sub), n_open=len(o), n_reporters=int(sub["reporter_hash"].nunique()),
        mean_sev=float(o["severity"].mean()) if len(o) else 0.0, max_sev=float(o["severity"].max()) if len(o) else 0.0,
        n_last7=int((age <= 7).sum()), n_last14=int((age <= 14).sum()), n_prev14=int(((age > 14) & (age <= 28)).sum()),
        n_last28=int((age <= 28).sum()), rate_per_day=float(len(sub) / max(float(age.max()), 7.0)),
        days_since_resolved=_days_since_resolved(sub, now),
        days_since_last=float(age.min()), mean_open_age=float(ages_o.mean()) if len(o) else 0.0,
        net_feedback=float(net_total), share_resolved=float(1 - len(o) / len(sub)), baseline_score=float(score))


def _days_since_resolved(sub: pd.DataFrame, now: pd.Timestamp) -> float:
    done = sub["resolved_at"][sub["resolved_at"] <= now].dropna()
    return float(min((now - done.max()).total_seconds() / 86400, 365.0)) if len(done) else 365.0


def _net_as_of(votes: pd.DataFrame, ids, t: pd.Timestamp) -> float:
    if votes is None or votes.empty:
        return 0.0
    v = votes[(votes["created_at"] <= t) & votes["report_id"].isin(ids)]
    return float(v["value"].sum())


# ------------------------------------------------------------------- dataset
def build_dataset(df: pd.DataFrame, votes: pd.DataFrame, eps_m: float = settings.DBSCAN_EPS_M,
                  min_samples: int = settings.DBSCAN_MIN_SAMPLES, every_days: int = settings.RECURRENCE_SNAPSHOT_EVERY_DAYS,
                  horizon_days: int = settings.RECURRENCE_HORIZON_DAYS,
                  min_history_days: int = settings.RECURRENCE_MIN_HISTORY_DAYS) -> pd.DataFrame:
    """One row per (snapshot date, hotspot). Features use the past; the label uses the following H days."""
    df = df[df["status"] != "rejected"].reset_index(drop=True)
    if df.empty:
        return pd.DataFrame(columns=["snapshot", "label", *FEATURES, "baseline_score"])
    t_first = df["created_at"].min() + pd.Timedelta(days=min_history_days)
    t_last = df["created_at"].max() - pd.Timedelta(days=horizon_days)
    rows = []
    for t in pd.date_range(t_first, t_last, freq=f"{every_days}D"):
        hist = df[df["created_at"] <= t].reset_index(drop=True)          # <- only the past
        fut = df[(df["created_at"] > t) & (df["created_at"] <= t + pd.Timedelta(days=horizon_days))]
        labels = hotspots.detect(hist, eps_m, min_samples)
        for g in hotspots.group_locations(hist, labels):
            if g["cluster_label"] < 0:
                continue                                                   # model concerns established hotspots only
            sub = hist.iloc[g["idx"]]
            feats = location_features(sub, t, _net_as_of(votes, set(sub["id"]), t))
            radius = max(g["radius_m"], eps_m)
            hit = len(fut) > 0 and bool((haversine_m(g["centroid_lat"], g["centroid_lon"], fut["latitude"].to_numpy(),
                                                      fut["longitude"].to_numpy()) <= radius).any())
            rows.append(dict(snapshot=t, label=int(hit), **feats))
    return pd.DataFrame(rows)


def temporal_split(ds: pd.DataFrame, horizon_days: int = settings.RECURRENCE_HORIZON_DAYS, test_frac: float = 0.3):
    """Train on early snapshots, test on later ones, with an H-day gap so train labels never overlap the test period."""
    times = np.sort(ds["snapshot"].unique())
    cut = times[int(len(times) * (1 - test_frac))]
    train = ds[ds["snapshot"] <= pd.Timestamp(cut) - pd.Timedelta(days=horizon_days)]
    test = ds[ds["snapshot"] > cut]
    return train, test, pd.Timestamp(cut)


# -------------------------------------------------------------------- models
def make_models() -> dict:
    """Small, regularised models: with a few hundred examples, simple beats flexible."""
    return {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000, class_weight="balanced")),
        "random_forest": RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=10,
                                                class_weight="balanced", random_state=42),
        "gradient_boosting": GradientBoostingClassifier(n_estimators=100, max_depth=2, learning_rate=0.05, subsample=0.8,
                                                        min_samples_leaf=10, random_state=42),
    }


def _safe_auc(y, p):
    return float(roc_auc_score(y, p)) if len(set(y)) == 2 else None


def _rolling_cv_auc(model_factory, train: pd.DataFrame, n_folds: int = 3) -> tuple[float | None, float | None]:
    """Expanding-window CV on TRAIN only: always validate on a later period than the one trained on."""
    times = np.sort(train["snapshot"].unique())
    if len(times) < n_folds + 2:
        return None, None
    edges = np.array_split(times, n_folds + 1)
    aucs = []
    for k in range(1, n_folds + 1):
        tr = train[train["snapshot"].isin(np.concatenate(edges[:k]))]
        va = train[train["snapshot"].isin(edges[k])]
        if tr["label"].nunique() < 2 or va["label"].nunique() < 2:
            continue
        m = model_factory().fit(tr[FEATURES], tr["label"])
        aucs.append(roc_auc_score(va["label"], m.predict_proba(va[FEATURES])[:, 1]))
    return (float(np.mean(aucs)), float(np.std(aucs))) if aucs else (None, None)


def check_trainable(ds: pd.DataFrame) -> str | None:
    """Return a reason string if there isn't enough data to train honestly, else None."""
    if len(ds) < settings.RECURRENCE_MIN_ROWS:
        return f"Only {len(ds)} training examples; at least {settings.RECURRENCE_MIN_ROWS} are needed."
    pos = int(ds["label"].sum())
    if min(pos, len(ds) - pos) < settings.RECURRENCE_MIN_PER_CLASS:
        return f"Too few examples of one class (positives={pos}, negatives={len(ds) - pos})."
    return None


def train_and_evaluate(ds: pd.DataFrame, meta: dict | None = None) -> tuple[object, dict]:
    reason = check_trainable(ds)
    if reason:
        raise ValueError(reason)
    train, test, cut = temporal_split(ds)
    if len(train) < 50 or len(test) < 30 or train["label"].nunique() < 2:
        raise ValueError("Not enough data after the time-based split. Collect more weeks of reports.")
    results = {}
    # baselines need no training: they just rank hotspots by a single number
    for name, col in (("baseline_priority_score", "baseline_score"), ("baseline_recent_activity", "n_last14")):
        results[name] = dict(test_auc=_safe_auc(test["label"], test[col]),
                             test_ap=float(average_precision_score(test["label"], test[col])), cv_auc=None, cv_std=None, brier=None)
    fitted = {}
    for name, factory in ((n, (lambda n=n: make_models()[n])) for n in make_models()):
        cv, sd = _rolling_cv_auc(factory, train)
        m = factory().fit(train[FEATURES], train["label"])
        p = m.predict_proba(test[FEATURES])[:, 1]
        results[name] = dict(test_auc=_safe_auc(test["label"], p), test_ap=float(average_precision_score(test["label"], p)),
                             cv_auc=cv, cv_std=sd, brier=float(brier_score_loss(test["label"], p)))
        fitted[name] = (m, p)
    # model selection uses CROSS-VALIDATION ON TRAIN, never the test score
    best = max(fitted, key=lambda n: (results[n]["cv_auc"] if results[n]["cv_auc"] is not None else -1))
    m_best, p_best = fitted[best]
    fpr, tpr, _ = roc_curve(test["label"], p_best)
    fpr_b, tpr_b, _ = roc_curve(test["label"], test["baseline_score"])
    imp = permutation_importance(m_best, test[FEATURES], test["label"], scoring="roc_auc", n_repeats=20, random_state=0)
    bins = pd.qcut(pd.Series(p_best), q=min(5, len(set(p_best))), duplicates="drop")
    calib = (pd.DataFrame({"p": p_best, "y": test["label"].to_numpy(), "bin": bins}).groupby("bin", observed=True)
             .agg(mean_predicted=("p", "mean"), observed_rate=("y", "mean"), n=("y", "size")).reset_index(drop=True))
    final = make_models()[best].fit(ds[FEATURES], ds["label"])        # deployment model: refit on all data
    card = dict(
        trained_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), best_model=best, features=FEATURES,
        horizon_days=settings.RECURRENCE_HORIZON_DAYS, n_rows=len(ds), n_train=len(train), n_test=len(test),
        positive_rate_train=float(train["label"].mean()), positive_rate_test=float(test["label"].mean()),
        split_cut=str(cut), n_snapshots=int(ds["snapshot"].nunique()), results=results,
        roc=dict(model=dict(fpr=fpr.tolist(), tpr=tpr.tolist()), baseline=dict(fpr=fpr_b.tolist(), tpr=tpr_b.tolist())),
        calibration=calib.round(3).to_dict("records"),
        importance=[dict(feature=f, importance=float(m), std=float(s)) for f, m, s in
                    sorted(zip(FEATURES, imp.importances_mean, imp.importances_std), key=lambda x: -x[1])],
        useful=bool(results[best]["test_auc"] is not None and results[best]["test_auc"] >= settings.RECURRENCE_MIN_USEFUL_AUC
                    and results[best]["test_auc"] >= settings.RECURRENCE_MIN_MARGIN + max(
                        results["baseline_priority_score"]["test_auc"] or 0, results["baseline_recent_activity"]["test_auc"] or 0)),
        min_margin=settings.RECURRENCE_MIN_MARGIN,
        **(meta or {}))
    card["importance"].sort(key=lambda d: -d["importance"])
    return final, card


# --------------------------------------------------------------- persistence
def save(model, card: dict) -> None:
    settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, settings.MODEL_DIR / "recurrence_model.joblib")
    (settings.MODEL_DIR / "model_card.json").write_text(json.dumps(card, indent=2, default=str), encoding="utf-8")


def load_card() -> dict | None:
    p = settings.MODEL_DIR / "model_card.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load_for_scope(include_synthetic: bool):
    """Return the model only if it is useful AND was trained on the same kind of data being viewed."""
    card = load_card()
    p = settings.MODEL_DIR / "recurrence_model.joblib"
    if not card or not p.exists() or not card.get("useful") or card.get("features") != FEATURES:
        return None
    if bool(card.get("trained_on_synthetic")) != bool(include_synthetic):
        return None
    return joblib.load(p)


def predict_risk(model, feats: dict) -> float:
    return float(model.predict_proba(pd.DataFrame([{k: feats[k] for k in FEATURES}]))[:, 1][0])


def train_from_db(include_synthetic: bool = False, persist: bool = True) -> tuple[object, dict]:
    from db.connection import transaction
    from db.repositories import feedback as fb_repo
    from db.repositories import reports as repo
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic)
        votes = fb_repo.fetch_votes_df(conn, include_synthetic)
    ds = build_dataset(df, votes)
    meta = dict(trained_on_synthetic=bool(include_synthetic), n_reports=int((df["status"] != "rejected").sum()),
                date_from=str(df["created_at"].min()), date_to=str(df["created_at"].max()))
    model, card = train_and_evaluate(ds, meta)
    if persist:
        save(model, card)
    return model, card


def evaluate_across_seeds(seeds=(101, 102, 103, 104, 105)) -> pd.DataFrame:
    """Robustness check on FRESH synthetic worlds (no database): train/test the same way on each seed."""
    from analytics.synthetic import REFERENCE_NOW, generate
    rows = []
    for sd in seeds:
        g = generate(seed=sd, now=REFERENCE_NOW)
        ds = build_dataset(g["reports"], g["votes"])
        try:
            _, card = train_and_evaluate(ds)
        except ValueError:
            continue
        for name, r in card["results"].items():
            rows.append(dict(seed=sd, model=name, test_auc=r["test_auc"], test_ap=r["test_ap"], n_rows=card["n_rows"]))
    return pd.DataFrame(rows)
