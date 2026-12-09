import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from config import settings
from db.connection import transaction
from db.repositories import snapshots
from services import report_service
from ui.components import common, maps, tour
from ui.components.layout import footer, page_header

page_header("Cleanliness map", "Every report on one map. Dot colour shows severity; circles show priority hotspots.", eyebrow="Community")
syn = common.include_synthetic()
common.synthetic_banner()
tour.render("map", tour.MAP_STEPS)
df = report_service.public_reports(syn)
if df.empty:
    st.info("No reports to show yet.")
    st.stop()

with st.sidebar:
    st.markdown("**Map filters**")
    statuses = st.multiselect("Status", list(settings.STATUS_LABELS)[:3], default=list(settings.OPEN_STATUSES),
                              format_func=settings.STATUS_LABELS.get)
    cats = st.multiselect("Category", list(settings.CATEGORIES), format_func=settings.CATEGORIES.get)
    min_sev = st.slider("Minimum severity", 1, 4, 1)
    days = st.slider("Reported in the last (days)", 7, 365, 90)
    show_markers = st.toggle("Report markers", True)
    show_heat = st.toggle("Heatmap", False)
    show_hot = st.toggle("Hotspot circles (priority)", True)

v = df[df["severity"] >= min_sev]
if statuses:
    v = v[v["status"].isin(statuses)]
if cats:
    v = v[v["category"].isin(cats)]
v = v[v["created_at"] >= v["created_at"].max() - pd.Timedelta(days=days)]

m = maps.base_map()
maps.fit(m, v)
if show_heat:
    maps.add_heat(m, v)
if show_markers:
    maps.add_markers(m, v)
shown_run = None
if show_hot:
    with transaction() as conn:
        run = snapshots.latest_run(conn, syn)
        ranked = snapshots.ranked_df(conn, run["id"]) if run else None
    if ranked is not None and len(ranked):
        maps.add_hotspots(m, ranked)
        shown_run = run["run_at"]
st.caption(f"Showing {len(v)} report(s). Marker colour = severity "
           "(green minor to red severe); circle colour = priority level.")
st_folium(m, height=620, use_container_width=True, returned_objects=[])
if shown_run:
    st.caption(f"Hotspot circles come from the analytics run of {shown_run} UTC. " + common.NO_ACTION_NOTE)

footer()
