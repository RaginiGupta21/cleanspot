import pandas as pd
import plotly.express as px
import streamlit as st

from analytics import eda, hotspots, priority, quality, recurrence, trends
from analytics.pipeline import run_pipeline
from config import settings
from db.connection import transaction
from db.repositories import reports as repo
from analytics.pipeline import run_pipeline
from services import analytics_service
from services.rbac import PermissionDenied, can
from ui.components import common, tour
from ui.components.auth_ui import guard
from ui.components.layout import footer, page_header

actor = guard("analytics.view", "Analytics is available to analyst, government and administrator accounts.")
page_header("Analytics", "Exploration, hotspot detection, model results and data quality.", eyebrow="Insights")
syn = common.include_synthetic()
common.synthetic_banner()
tour.render("analytics", tour.ANALYTICS_STEPS)

with transaction() as conn:
    df = repo.fetch_reports_df(conn, syn)
df = df[df["status"] != "rejected"].reset_index(drop=True)
if df.empty:
    st.info("No data yet.")
    st.stop()

tab_names = ["Overview", "Trends and timing", "Hotspot detection", "Model training", "Resolution", "Data quality"]
if can(actor, "analytics.run"):
    tab_names.append("Operations")
tabs = st.tabs(tab_names)
tab_over, tab_time, tab_geo, tab_ml, tab_res, tab_q = tabs[:6]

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

with tab_ml:
    st.markdown("### Can we predict where reports will keep coming?")
    st.write(f"**Task:** for each established hotspot, predict whether a *new* report appears nearby in the next "
             f"{settings.RECURRENCE_HORIZON_DAYS} days. **Label** = what actually happened next (no manual labelling). "
             "**Split** = by time (train on the past, test on the future) with a gap, so the model never sees the future. "
             "**Baselines** = the priority score alone and a simple 'recent activity' count. A model is only used if it beats the better baseline by a clear margin (0.03 ROC-AUC).")
    card = recurrence.load_card()
    if card is None:
        st.info("No model trained yet. Run `python scripts/train_model.py` (add `--synthetic` for demo data) "
                "or train it from the Admin page.")
    else:
        if card.get("trained_on_synthetic"):
            st.warning("This model was trained on **synthetic** data. It shows the method works, not real-world accuracy.")
        c = st.columns(4)
        c[0].metric("Examples", card["n_rows"]); c[1].metric("Train / test", f"{card['n_train']} / {card['n_test']}")
        c[2].metric("Positive rate (test)", f"{card['positive_rate_test']:.0%}")
        best = card["results"][card["best_model"]]
        c[3].metric("Test ROC-AUC", "n/a" if best["test_auc"] is None else f"{best['test_auc']:.2f}", help="0.5 = random guessing, 1.0 = perfect")
        res = pd.DataFrame(card["results"]).T.reset_index().rename(columns={
            "index": "Model", "test_auc": "Test ROC-AUC", "test_ap": "Test avg. precision", "cv_auc": "CV ROC-AUC (train)",
            "cv_std": "CV std", "brier": "Brier"}).round(3)
        st.dataframe(res[["Model", "CV ROC-AUC (train)", "CV std", "Test ROC-AUC", "Test avg. precision", "Brier"]], hide_index=True, width="stretch")
        if card["useful"]:
            st.success(f"Selected model: **{card['best_model']}**. It beats chance and the best baseline by the required margin, so its recurrence risk "
                       "appears (labelled experimental) on the Priority page.")
        else:
            st.info(f"Selected model (by cross-validation): **{card['best_model']}**. It does **not** beat the simple baselines "
                    "by the required margin on the test period, so it is **not used** in the rankings. The explainable score stays the "
                    "primary signal. This is a legitimate result: simple heuristics often match small-data models.")
        a, b = st.columns(2)
        a.plotly_chart(eda.roc_fig(card), width="stretch")
        b.plotly_chart(eda.calibration_fig(card), width="stretch")
        st.plotly_chart(eda.importance_fig(card), width="stretch")
        st.caption(f"Trained {card['trained_at']} UTC · test period starts {card['split_cut'][:10]} · "
                   "full details in docs/MODEL_CARD.md")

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

if can(actor, "analytics.run"):
    with tabs[6]:
        st.markdown("#### Recompute hotspots and priorities")
        c1, c2 = st.columns(2)
        eps_in = c1.number_input("eps (m)", 20, 500, settings.DBSCAN_EPS_M, 5)
        ms_in = c2.number_input("min_samples", 2, 10, settings.DBSCAN_MIN_SAMPLES)
        if st.button("Recompute now", type="primary"):
            try:
                res = analytics_service.run_analytics(actor, syn, float(eps_in), int(ms_in))
                st.session_state["last_run"] = res
                st.success(f"Run {res['run_id']} saved: {res['meta']['n_clusters']} clusters from {res['meta']['n_reports']} reports.")
            except PermissionDenied as exc:
                st.error(str(exc))
        last = st.session_state.get("last_run")
        if last is not None and len(last["ranked"]):
            st.markdown("**Weight sensitivity** (each weight shifted by 10 points)")
            st.dataframe(priority.weight_sensitivity(last["ranked"]), hide_index=True, width="stretch")
            st.caption("Spearman close to 1 and full top-5 overlap mean the ranking is robust to the exact weights.")
        st.markdown("#### Train the prediction model")
        use_syn = st.checkbox("Train on synthetic demo data", value=syn)
        if st.button("Train or re-train model"):
            with st.spinner("Building snapshots and training..."):
                try:
                    card = analytics_service.train_model(actor, use_syn)
                    st.success(f"Done. Selected {card['best_model']}; shown in the app: {'yes' if card['useful'] else 'no (does not beat baselines)'}.")
                except ValueError as exc:
                    st.warning(f"Cannot train yet: {exc}")
        st.markdown("#### Export anonymised data")
        desc = st.checkbox("Include descriptions (PII-redacted)")
        if can(actor, "export.data"):
            out = analytics_service.export_dataframe(actor, syn, desc)
            st.write(f"{len(out)} rows. No reporter identifiers; coordinates rounded.")
            st.download_button("Download CSV", out.to_csv(index=False), "cleanspot_export.csv", "text/csv")
footer()
