"""Trend analysis. Conservative by design: refuses to over-interpret sparse data."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import stats

_LAYOUT = dict(margin=dict(l=10, r=10, t=40, b=10), template="plotly_white")
MIN_WEEKS_SLOPE = 4
MIN_WEEKS_FORECAST = 8


def weekly_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Reports per ISO-style week (starting Monday), zero-filled, with a 4-week rolling mean."""
    if df.empty:
        return pd.DataFrame(columns=["week", "reports", "rolling_4w"])
    week = df["created_at"].dt.to_period("W-SUN").dt.start_time
    s = week.value_counts().sort_index()
    full = pd.date_range(s.index.min(), s.index.max(), freq="7D")
    s = s.reindex(full, fill_value=0)
    out = pd.DataFrame({"week": s.index, "reports": s.values})
    out["rolling_4w"] = out["reports"].rolling(4, min_periods=1).mean()
    return out


def trend_slope(weekly: pd.DataFrame) -> dict | None:
    """Linear trend in weekly counts. Returns None when there are too few weeks."""
    if len(weekly) < MIN_WEEKS_SLOPE:
        return None
    x = np.arange(len(weekly))
    y = weekly["reports"].to_numpy(dtype=float)
    if np.allclose(y, y[0]):
        return dict(slope=0.0, p_value=1.0, r2=0.0, n_weeks=len(weekly))
    res = stats.linregress(x, y)
    return dict(slope=float(res.slope), p_value=float(res.pvalue), r2=float(res.rvalue ** 2), n_weeks=len(weekly))


def simple_forecast(weekly: pd.DataFrame, horizon: int = 4) -> pd.DataFrame | None:
    """Indicative linear projection; only with >= 8 weeks of data, otherwise None."""
    if len(weekly) < MIN_WEEKS_FORECAST:
        return None
    recent = weekly.tail(12)
    x = np.arange(len(recent))
    slope, intercept = np.polyfit(x, recent["reports"].to_numpy(dtype=float), 1)
    future_x = np.arange(len(recent), len(recent) + horizon)
    last = weekly["week"].iloc[-1]
    return pd.DataFrame({"week": [last + pd.Timedelta(weeks=i + 1) for i in range(horizon)],
                         "forecast": np.clip(intercept + slope * future_x, 0, None)})


def weekly_fig(weekly: pd.DataFrame, forecast: pd.DataFrame | None = None):
    fig = go.Figure()
    fig.add_bar(x=weekly["week"], y=weekly["reports"], name="Weekly reports", marker_color="#a9d6c0")
    fig.add_scatter(x=weekly["week"], y=weekly["rolling_4w"], name="4-week average", line=dict(color="#1b7f5c", width=3))
    if forecast is not None:
        fig.add_scatter(x=forecast["week"], y=forecast["forecast"], name="Indicative projection",
                        line=dict(color="#c0392b", dash="dash"))
    fig.update_layout(title="Reports per week", **_LAYOUT, legend=dict(orientation="h", y=-0.15))
    return fig


def category_weekly_fig(df: pd.DataFrame, labels: dict):
    if df.empty:
        return go.Figure()
    d = df.copy()
    d["week"] = d["created_at"].dt.to_period("W-SUN").dt.start_time
    d["category"] = d["category"].map(labels)
    g = d.groupby(["week", "category"]).size().reset_index(name="reports")
    import plotly.express as px
    return px.area(g, x="week", y="reports", color="category", title="Weekly reports by category").update_layout(**_LAYOUT)


def resolution_times(df: pd.DataFrame) -> pd.DataFrame:
    r = df[(df["status"] == "resolved") & df["resolved_at"].notna()].copy()
    r["days_to_resolve"] = (r["resolved_at"] - r["created_at"]).dt.total_seconds() / 86400
    r["resolved_by"] = r["resolution_source"].fillna("unknown")
    return r[["public_id", "days_to_resolve", "resolved_by"]]


def velocity_label(created: pd.Series, now: pd.Timestamp, window_days: int = 14) -> str:
    """rising / stable / falling: reports in the last window vs the window before it."""
    recent = int((created >= now - pd.Timedelta(days=window_days)).sum())
    prev = int(((created < now - pd.Timedelta(days=window_days)) &
                (created >= now - pd.Timedelta(days=2 * window_days))).sum())
    if recent > prev:
        return "rising"
    if recent < prev:
        return "falling"
    return "stable"
