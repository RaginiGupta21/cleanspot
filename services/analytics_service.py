"""Permission-checked entry points for analytics operations used by the UI."""
from __future__ import annotations

import pandas as pd

from analytics import recurrence
from analytics.pipeline import run_pipeline
from config import settings
from db.connection import transaction
from db.repositories import users as users_repo
from services import export_service
from services.rbac import Actor, require


def _audit(actor: Actor, action: str, detail: str | None = None):
    with transaction() as conn:
        users_repo.audit(conn, actor_id=actor.user_id, actor_name=actor.username, actor_role=actor.role,
                         action=action, detail=detail)


def run_analytics(actor: Actor, include_synthetic: bool, eps_m: float = settings.DBSCAN_EPS_M,
                  min_samples: int = settings.DBSCAN_MIN_SAMPLES) -> dict:
    require(actor, "analytics.run")
    res = run_pipeline(include_synthetic, eps_m, min_samples)
    _audit(actor, "analytics_run", f"run {res['run_id']}, eps={eps_m}, min_samples={min_samples}")
    return res


def train_model(actor: Actor, include_synthetic: bool) -> dict:
    require(actor, "model.train")
    _, card = recurrence.train_from_db(include_synthetic)
    _audit(actor, "model_trained", f"best={card['best_model']}, useful={card['useful']}")
    return card


def export_dataframe(actor: Actor, include_synthetic: bool, include_description: bool) -> pd.DataFrame:
    require(actor, "export.data")
    df = export_service.export_public_df(include_synthetic, include_description)
    _audit(actor, "data_export", f"{len(df)} rows")
    return df
