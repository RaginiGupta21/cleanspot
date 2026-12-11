import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from analytics.pipeline import ensure_snapshot
from config import settings
from db.connection import transaction
from db.repositories import reports as report_repo
from db.repositories import snapshots
from ui.components import common, maps, tour
from ui.components.layout import callout, footer, page_header

page_header("Priority rankings", "Locations ranked by a transparent score. Every score shows how it was built.", eyebrow="Community")
syn = common.include_synthetic()
common.synthetic_banner()
tour.render("priority", tour.PRIORITY_STEPS)
callout(common.NO_ACTION_NOTE, "neutral")

run_id = ensure_snapshot(syn)
if run_id is None:
    st.info("No reports yet, so there is nothing to rank.")
    st.stop()

with transaction() as conn:
    run = snapshots.latest_run(conn, syn)
    ranked = snapshots.ranked_df(conn, run_id)
    total_now = report_repo.count_active(conn, syn)

new_since = total_now - run["n_reports"]
st.caption(f"Snapshot computed {run['run_at']} UTC from {run['n_reports']} reports "
           f"({run['n_clusters']} cluster{'s' if run['n_clusters'] != 1 else ''}, {run['noise_ratio']:.0%} isolated). "
           + (f"{new_since} newer report(s) are not included until a moderator refreshes it." if new_since > 0 else ""))
if ranked.empty:
    st.info("No open reports to rank.")
    st.stop()

fl = st.multiselect("Show levels", ["Critical", "High", "Medium", "Low"], default=["Critical", "High", "Medium", "Low"])
hide_single = st.checkbox("Hide isolated single reports", value=False)
v = ranked[ranked["level"].isin(fl)]
if hide_single:
    v = v[v["cluster_label"] >= 0]
v = v.reset_index(drop=True)
v.insert(0, "Rank", v.index + 1)

has_risk = v["recurrence_risk"].notna().any()
cols = ["Rank", "label", "level", "score", "confidence", "n_open", "n_reporters", "trend"] + (["recurrence_risk"] if has_risk else []) + ["n_authority_responses"]
st.dataframe(
    v[cols].rename(columns={"recurrence_risk": "Recurrence risk (experimental)",
        "label": "Location", "level": "Priority", "score": "Score", "confidence": "Evidence confidence",
        "n_open": "Open reports", "n_reporters": "Reporters", "trend": "Trend (14d)",
        "n_authority_responses": "Official responses"}),
    hide_index=True, width="stretch",
    column_config={"Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
                   "Recurrence risk (experimental)": st.column_config.ProgressColumn("Recurrence risk (experimental)", min_value=0, max_value=1, format="%.2f")})
if has_risk:
    st.caption(f"Recurrence risk = model-estimated chance of a new report nearby within {settings.RECURRENCE_HORIZON_DAYS} days. "
               "It is separate from the priority score. See Analytics > Model training for how well it works.")
st.download_button("Download ranking (CSV)", v.drop(columns=["hotspot_id", "report_ids", "explanation"]).to_csv(index=False),
                   "cleanspot_priority_ranking.csv", "text/csv")

st.markdown("### Why is each location ranked this way?")
w = settings.WEIGHTS
for r in v.head(15).itertuples():
    with st.expander(f"#{r.Rank} · {r.label} · {r.level} ({r.score:.0f})"):
        st.markdown(f"{common.level_badge(r.level)} &nbsp; confidence **{r.confidence}**", unsafe_allow_html=True)
        st.write(r.explanation)
        contrib = {"Severity": w["severity"] * r.severity_c * 100, "Frequency": w["frequency"] * r.frequency_c * 100,
                   "Recency": w["recency"] * r.recency_c * 100, "Community feedback": w["feedback"] * r.feedback_c * 100}
        fig = px.bar(x=list(contrib.values()), y=list(contrib), orientation="h",
                     labels={"x": "Points contributed to the score", "y": ""}, color_discrete_sequence=["#1b7f5c"])
        fig.update_layout(height=200, margin=dict(l=0, r=0, t=10, b=0), template="plotly_white")
        st.plotly_chart(fig, width="stretch", key=f"c{r.hotspot_id}")
        st.caption(f"Open report IDs: {r.report_ids}")
        if r.n_authority_responses == 0:
            st.caption("No authority response recorded for these reports.")

st.markdown("### Where they are")
m = maps.base_map()
maps.fit(m, v.rename(columns={"centroid_lat": "latitude", "centroid_lon": "longitude"}))
maps.add_hotspots(m, v)
st_folium(m, height=450, use_container_width=True, returned_objects=[])

footer()
