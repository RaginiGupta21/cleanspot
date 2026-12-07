"""Explainable priority score.

Score = 100 * (w_sev*Severity + w_freq*Frequency + w_rec*Recency + w_fb*Feedback)

Every component is scaled 0..1 and shown to the user. A score means "needs attention, based on
community-reported evidence". It never means anyone has acted.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from config import settings

COMPONENTS = ("severity", "frequency", "recency", "feedback")


def components(severities, ages_days, net_feedback: float) -> dict:
    """Four 0..1 components for ONE location, using its OPEN reports only."""
    sev = (np.asarray(severities, dtype=float) - 1) / 3.0
    ages = np.asarray(ages_days, dtype=float)
    if sev.size == 0:
        return dict(severity=0.0, frequency=0.0, recency=0.0, feedback=0.0)
    w = settings.SEVERITY_MEAN_WEIGHT
    severity = w * sev.mean() + (1 - w) * sev.max()
    n_recent = int((ages <= settings.FREQ_WINDOW_DAYS).sum())
    frequency = min(1.0, math.log1p(n_recent) / math.log1p(settings.FREQ_REF_REPORTS))
    recency = float(np.mean(np.exp(-math.log(2) * np.clip(ages, 0, None) / settings.RECENCY_HALF_LIFE_DAYS)))
    feedback = float(np.clip(net_feedback / settings.FEEDBACK_SATURATION, 0.0, 1.0))
    return dict(severity=float(severity), frequency=float(frequency), recency=recency, feedback=feedback)


def total_score(comp: dict, weights: dict | None = None) -> float:
    w = weights or settings.WEIGHTS
    return float(100 * sum(w[k] * comp[k] for k in COMPONENTS))


def confidence(n_reporters: int, n_verified: int) -> str:
    """How much independent evidence backs the score (not how bad the spot is)."""
    pts = (2 if n_reporters >= 3 else 1 if n_reporters == 2 else 0) + (1 if n_verified >= 1 else 0)
    return "High" if pts >= 3 else "Medium" if pts == 2 else "Low"


def level_for(score: float, conf: str) -> tuple[str, bool]:
    """Map score to a level. Low-confidence locations can't be Critical. Returns (level, capped)."""
    level = next(name for name, thr in settings.LEVEL_THRESHOLDS if score >= thr)
    if level == "Critical" and conf == "Low":
        return "High", True
    return level, False


def _age_text(days: float) -> str:
    if days < 1:
        return "today"
    d = int(days)
    return f"{d} day{'s' if d != 1 else ''} ago"


def explain(level, n_open, n_reporters, n_recent, n_severe, latest_age, net, conf, capped) -> str:
    s = (f"{level} priority: {n_open} open report{'s' if n_open != 1 else ''} from {n_reporters} "
         f"independent reporter{'s' if n_reporters != 1 else ''}; {n_recent} in the last {settings.FREQ_WINDOW_DAYS} days, "
         f"{n_severe} rated serious or severe; latest report {_age_text(latest_age)}; "
         f"community feedback net {net:+d}. Evidence confidence: {conf}.")
    if capped:
        s += " Held below Critical because the evidence is thin (low confidence)."
    return s


def score_location(severities, ages_days, net_feedback, n_reporters, n_verified, weights=None) -> dict:
    ages = np.asarray(ages_days, dtype=float)
    sev = np.asarray(severities)
    comp = components(sev, ages, net_feedback)
    score = total_score(comp, weights)
    conf = confidence(n_reporters, n_verified)
    level, capped = level_for(score, conf)
    text = explain(level, len(sev), n_reporters, int((ages <= settings.FREQ_WINDOW_DAYS).sum()),
                   int((sev >= 3).sum()), float(ages.min()) if len(ages) else 0.0, int(net_feedback), conf, capped)
    return dict(score=round(score, 1), level=level, severity_c=comp["severity"], frequency_c=comp["frequency"],
                recency_c=comp["recency"], feedback_c=comp["feedback"], confidence=conf, explanation=text)


def weight_sensitivity(ranked: pd.DataFrame, delta: float = 0.10, top_k: int = 5) -> pd.DataFrame:
    """Shift each weight by +/- delta (others rescaled) and measure how stable the ranking is."""
    comps = {"severity": "severity_c", "frequency": "frequency_c", "recency": "recency_c", "feedback": "feedback_c"}
    if len(ranked) < 3:
        return pd.DataFrame(columns=["scenario", "spearman", f"top{top_k}_overlap"])
    base_w = settings.WEIGHTS
    base = sum(base_w[k] * ranked[c] for k, c in comps.items())
    rows = []
    for k in comps:
        for sign in (+1, -1):
            w = dict(base_w)
            w[k] = min(max(w[k] + sign * delta, 0.0), 1.0)
            rest = sum(v for kk, v in base_w.items() if kk != k)
            for kk in w:
                if kk != k:
                    w[kk] = base_w[kk] * (1 - w[k]) / rest if rest else 0
            alt = sum(w[kk] * ranked[c] for kk, c in comps.items())
            rho = float(base.rank().corr(alt.rank()))
            top_a = set(base.nlargest(top_k).index)
            top_b = set(alt.nlargest(top_k).index)
            rows.append(dict(scenario=f"{k} weight {sign * delta:+.0%}", spearman=round(rho, 3),
                             **{f"top{top_k}_overlap": len(top_a & top_b) / min(top_k, len(ranked))}))
    return pd.DataFrame(rows)
