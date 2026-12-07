import pandas as pd
import plotly.express as px
import streamlit as st

from analytics import eda, hotspots, priority, quality, trends
from analytics.pipeline import run_pipeline
from config import settings
from db.connection import transaction
from db.repositories import reports as repo
from ui.components import common

st.title("📈 Analytics")
syn = common.include_synthetic()
common.synthetic_banner()

with transaction() as conn:
    df = repo.fetch_reports_df(conn, syn)
df = df[df["status"] != "rejected"].reset_index(drop=True)
if df.empty:
    st.info("No data yet.")
    st.stop()

tab_over, tab_time, tab_geo, tab_res, tab_q = st.tabs(
    ["Overview", "Trends & timing", "Hotspot detection", "Resolution", "Data quality"])

with tab_over:
    k = eda.kpis(df)
    c = st.columns(5)
    c[0].metric("Reports", k["total"]); c[1].metric("Open", k["open"]); c[2].metric("Resolved", k["resolved"])
    c[3].metric("Avg severity", f"{k['avg_severity']:.2f}"); c[4].metric("Last 7 days", k["last_7d"])
    a, b = st.columns(2)
    a.plotly_chart(eda.category_fig(df), width="stretch")
    b.plotly_chart(eda.severity_fig(df), width="stretch")
    a, b = st.columns(2)
    a.plotly_chart(eda.status_fig(df), width="stretch")
    b.plotly_chart(eda.category_severity_fig(df), width="stretch")

with tab_time:
    weekly = trends.weekly_counts(df)
    fc = trends.simple_forecast(weekly)
    st.plotly_chart(trends.weekly_fig(weekly, fc), width="stretch")
    sl = trends.trend_slope(weekly)
    if sl is None:
        st.info(f"Trend statistics need at least {trends.MIN_WEEKS_SLOPE} weeks of data.")
    else:
        direction = "rising" if sl["slope"] > 0 else "falling" if sl["slope"] < 0 else "flat"
        sig = "statistically distinguishable from noise" if sl["p_value"] < 0.05 else "not statistically significant"
        st.write(f"Weekly reports are **{direction}** by about {abs(sl['slope']):.2f} per week "
                 f"(R² = {sl['r2']:.2f}, p = {sl['p_value']:.3f}; {sig}, n = {sl['n_weeks']} weeks).")
        st.caption("A rising count can mean more people are using the app, not more litter. Treat as a signal, not proof.")
    if fc is None:
        st.caption(f"Projection is only shown with at least {trends.MIN_WEEKS_FORECAST} weeks of data.")
    st.plotly_chart(trends.category_weekly_fig(df, settings.CATEGORIES), width="stretch")
    st.plotly_chart(eda.dow_hour_fig(df), width="stretch")

with tab_geo:
    st.write("DBSCAN groups nearby reports into hotspots; reports with no neighbours are labelled isolated.")
    open_df = df[df["status"].isin(settings.OPEN_STATUSES)]
    c1, c2 = st.columns(2)
    eps = c1.slider("eps (metres)", 20, 300, settings.DBSCAN_EPS_M, 5)
    ms = c2.slider("min_samples", 2, 8, settings.DBSCAN_MIN_SAMPLES)
    labels = hotspots.detect(df, eps, ms)
    m = hotspots.metrics(df, labels)
    c = st.columns(3)
    c[0].metric("Clusters", m["n_clusters"]); c[1].metric("Isolated reports", f"{m['noise_ratio']:.0%}")
    c[2].metric("Silhouette", "n/a" if m["silhouette"] is None else f"{m['silhouette']:.2f}")
    kd = hotspots.k_distance(df, ms)
    if len(kd):
        st.plotly_chart(px.line(y=kd, labels={"x": "Reports (sorted)", "y": f"Distance to {ms}th neighbour (m)"},
                                title="k-distance plot: look for the elbow to choose eps").update_layout(template="plotly_white"),
                        width="stretch")
    st.dataframe(hotspots.tune_eps(df, min_samples=ms).round(3), hide_index=True, width="stretch")
    st.caption("Higher silhouette = tighter, better-separated clusters; very high noise or one giant cluster means eps is off.")

with tab_res:
    res = trends.resolution_times(df)
    if res.empty:
        st.info("No resolved reports yet.")
    else:
        st.plotly_chart(eda.resolution_fig(res), width="stretch")
        st.caption("This is time until a report was marked resolved on this platform (by community feedback or a moderator). "
                   "It is NOT the time an authority took to respond.")
        st.dataframe(res.groupby("resolved_by")["days_to_resolve"].describe().round(1), width="stretch")

with tab_q:
    q = quality.quality_report(df)
    st.dataframe(q["checks"], hide_index=True, width="stretch")
    st.markdown("**Known biases.** Areas with more active or more connected residents report more, so *few reports* does "
                "**not** mean *clean*. Reports show where people notice and report waste, not a full census of waste.")
