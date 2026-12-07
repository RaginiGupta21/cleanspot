"""Exploratory data analysis: summary numbers and Plotly figures."""
from __future__ import annotations

import pandas as pd
import plotly.express as px

from config import settings

LEVEL_COLORS = {"Critical": "#c0392b", "High": "#e67e22", "Medium": "#f1c40f", "Low": "#27ae60"}
SEV_COLORS = {"Minor": "#7fb88f", "Moderate": "#e8c547", "Serious": "#e8913a", "Severe": "#c0392b"}
_LAYOUT = dict(margin=dict(l=10, r=10, t=40, b=10), template="plotly_white")


def with_labels(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["category_label"] = d["category"].map(settings.CATEGORIES)
    d["severity_label"] = d["severity"].map(settings.SEVERITY_LABELS)
    d["status_label"] = d["status"].map(settings.STATUS_LABELS)
    off = pd.Timedelta(minutes=settings.LOCAL_UTC_OFFSET_MIN)
    d["local_time"] = d["created_at"] + off
    return d


def kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return dict(total=0, open=0, resolved=0, avg_severity=0.0, last_7d=0)
    now = pd.Timestamp.utcnow().tz_localize(None)
    return dict(
        total=len(df),
        open=int(df["status"].isin(settings.OPEN_STATUSES).sum()),
        resolved=int((df["status"] == "resolved").sum()),
        avg_severity=float(df["severity"].mean()),
        last_7d=int((df["created_at"] >= now - pd.Timedelta(days=7)).sum()),
    )


def category_fig(df):
    d = with_labels(df).groupby("category_label").size().reset_index(name="reports").sort_values("reports")
    return px.bar(d, x="reports", y="category_label", orientation="h", title="Reports by category",
                  color_discrete_sequence=["#1b7f5c"]).update_layout(**_LAYOUT, yaxis_title=None)


def severity_fig(df):
    d = with_labels(df)
    d = d.groupby(["severity", "severity_label"]).size().reset_index(name="reports")
    return px.bar(d, x="severity_label", y="reports", color="severity_label", color_discrete_map=SEV_COLORS,
                  title="Severity distribution", category_orders={"severity_label": list(settings.SEVERITY_LABELS.values())}
                  ).update_layout(**_LAYOUT, showlegend=False, xaxis_title=None)


def status_fig(df):
    d = with_labels(df).groupby("status_label").size().reset_index(name="reports")
    return px.pie(d, names="status_label", values="reports", hole=0.55, title="Report status",
                  color_discrete_sequence=px.colors.qualitative.Set2).update_layout(**_LAYOUT)


def category_severity_fig(df):
    d = with_labels(df).groupby(["category_label", "severity_label"]).size().reset_index(name="reports")
    return px.bar(d, x="category_label", y="reports", color="severity_label", color_discrete_map=SEV_COLORS,
                  title="Severity within each category").update_layout(**_LAYOUT, xaxis_title=None)


def dow_hour_matrix(df: pd.DataFrame) -> pd.DataFrame:
    d = with_labels(df)
    d["dow"] = d["local_time"].dt.day_name()
    d["hour"] = d["local_time"].dt.hour
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    m = d.pivot_table(index="dow", columns="hour", values="id", aggfunc="count", fill_value=0)
    return m.reindex(index=order, columns=range(24), fill_value=0)


def dow_hour_fig(df):
    m = dow_hour_matrix(df)
    return px.imshow(m, aspect="auto", color_continuous_scale="Greens", title="When are reports made? (local time)",
                     labels=dict(x="Hour of day", y="", color="Reports")).update_layout(**_LAYOUT)


def resolution_fig(res: pd.DataFrame):
    return px.histogram(res, x="days_to_resolve", color="resolved_by", nbins=20,
                        title="Days from report to 'resolved' status on this platform",
                        color_discrete_sequence=["#1b7f5c", "#2c6fbb"]).update_layout(**_LAYOUT, xaxis_title="Days")


# ------------------------------------------------------------- ML model figures
def roc_fig(card: dict):
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_scatter(x=card["roc"]["model"]["fpr"], y=card["roc"]["model"]["tpr"], name=f"{card['best_model']} (selected model)",
                    line=dict(color="#1b7f5c", width=3))
    fig.add_scatter(x=card["roc"]["baseline"]["fpr"], y=card["roc"]["baseline"]["tpr"], name="priority score alone",
                    line=dict(color="#e67e22", width=2))
    fig.add_scatter(x=[0, 1], y=[0, 1], name="random guessing", line=dict(color="#999", dash="dash"))
    fig.update_layout(title="ROC curve on the untouched test period", xaxis_title="False positive rate",
                      yaxis_title="True positive rate", **_LAYOUT, legend=dict(orientation="h", y=-0.25))
    return fig


def calibration_fig(card: dict):
    import plotly.graph_objects as go
    c = pd.DataFrame(card["calibration"])
    fig = go.Figure()
    fig.add_scatter(x=c["mean_predicted"], y=c["observed_rate"], mode="lines+markers", name="model", line=dict(color="#1b7f5c"))
    fig.add_scatter(x=[0, 1], y=[0, 1], name="perfect calibration", line=dict(color="#999", dash="dash"))
    fig.update_layout(title="Calibration: predicted vs observed rate", xaxis_title="Mean predicted probability",
                      yaxis_title="Observed share with new reports", **_LAYOUT, legend=dict(orientation="h", y=-0.25))
    return fig


def importance_fig(card: dict):
    d = pd.DataFrame(card["importance"]).sort_values("importance")
    return px.bar(d, x="importance", y="feature", orientation="h", error_x="std",
                  title="Permutation importance (drop in test ROC-AUC)", color_discrete_sequence=["#1b7f5c"]
                  ).update_layout(**_LAYOUT, yaxis_title=None)
