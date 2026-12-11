import pandas as pd
import streamlit as st

from analytics.pipeline import ensure_snapshot
from config import settings
from db.connection import transaction
from db.repositories import authority as authority_repo
from db.repositories import snapshots
from services import admin_service
from services.report_service import ReportError
from services.rbac import PermissionDenied
from ui.components import common, tour
from ui.components.auth_ui import guard
from ui.components.layout import callout, flash, footer, page_header

actor = guard("authority.respond", "The authority portal is for government accounts only.")
page_header("Authority portal", f"Signed in for {actor.organisation or 'your organisation'}. Review priorities and record official responses.",
            eyebrow="Government")
syn = common.include_synthetic()
common.synthetic_banner()
tour.render("authority", tour.AUTHORITY_STEPS)
callout("Only record what has actually happened, and always include a reference. Your response becomes public on the report, "
        "shown under your organisation's name.", "warn")

run_id = ensure_snapshot(syn)
if run_id is None:
    st.info("There are no reports to review yet.")
    st.stop()
with transaction() as conn:
    run = snapshots.latest_run(conn, syn)
    ranked = snapshots.ranked_df(conn, run_id)
    mine = authority_repo.list_by_actor(conn, actor.user_id)

st.markdown("### Priority queue")
st.caption(f"Snapshot computed {run['run_at']} UTC. Select a location to respond to its open reports.")
if ranked.empty:
    st.info("No open reports to act on.")
else:
    view = pd.DataFrame({"Location": ranked["label"], "Priority": ranked["level"], "Score": ranked["score"].round(0),
                         "Open reports": ranked["n_open"], "Confidence": ranked["confidence"],
                         "Responses logged": ranked["n_authority_responses"]})
    sel = st.dataframe(view, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", height=300)
    rows = sel.selection.rows if sel else []
    if rows:
        r = ranked.iloc[rows[0]]
        ids = [i.strip() for i in (r["report_ids"] or "").split(",") if i.strip()]
        st.markdown(f"#### {r['label']}  &nbsp; {common.level_badge(r['level'])}", unsafe_allow_html=True)
        st.write(r["explanation"])
        with st.form("respond_form", clear_on_submit=True):
            chosen = st.multiselect("Reports this response applies to", ids, default=ids)
            rtype = st.selectbox("What happened?", ["acknowledged", "action_reported", "cleared_confirmed", "forwarded"],
                                 format_func=settings.AUTHORITY_RESPONSE_LABELS.get)
            ref = st.text_input("Reference (required)", placeholder="Ticket number, letter number or email date")
            go = st.form_submit_button("Record response", type="primary")
        if go:
            try:
                n = admin_service.log_authority_response(actor, chosen, rtype, ref)
                flash(f"Response recorded for {n} report(s) under {actor.organisation or actor.label}. It is now visible on those reports.")
                st.rerun()
            except (ReportError, PermissionDenied) as exc:
                st.error(str(exc))

st.markdown("### Responses I have recorded")
if mine:
    st.dataframe(pd.DataFrame([{"Report": m["public_id"], "Response": settings.AUTHORITY_RESPONSE_LABELS[m["response_type"]],
                                "Reference": m["reference"], "Recorded (UTC)": m["created_at"]} for m in mine]),
                 hide_index=True, width="stretch")
else:
    st.caption("You have not recorded any responses yet.")
footer()
