import time

import streamlit as st

from analytics import priority, recurrence
from analytics.pipeline import run_pipeline
from config import settings
from db.connection import transaction
from db.repositories import admin as admin_repo
from db.repositories import reports as repo
from services import admin_service, auth, export_service, image_service, report_service
from ui.components import common

st.title("🔐 Admin")
MAX_TRIES, LOCK_SECONDS = 5, 60

# ------------------------------------------------------------------------- login
if "admin_id" not in st.session_state:
    with transaction() as conn:
        n_admins = admin_repo.count_admins(conn)
    if n_admins == 0:
        st.warning("No admin exists yet. In a terminal run:  `python scripts/create_admin.py <username>`")
        st.stop()
    locked = st.session_state.get("lock_until", 0) - time.time()
    if locked > 0:
        st.error(f"Too many failed attempts. Try again in {int(locked)} s.")
        st.stop()
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        go = st.form_submit_button("Sign in", type="primary")
    if go:
        aid = auth.authenticate(u, p)
        if aid:
            st.session_state.update(admin_id=aid, admin_name=u.strip(), fails=0)
            st.rerun()
        st.session_state["fails"] = st.session_state.get("fails", 0) + 1
        if st.session_state["fails"] >= MAX_TRIES:
            st.session_state["lock_until"] = time.time() + LOCK_SECONDS
            st.session_state["fails"] = 0
        st.error("Invalid username or password.")
    st.stop()

admin_id = st.session_state["admin_id"]
c1, c2 = st.columns([5, 1])
c1.caption(f"Signed in as **{st.session_state['admin_name']}**")
if c2.button("Sign out"):
    for k in ("admin_id", "admin_name"):
        st.session_state.pop(k, None)
    st.rerun()

syn = common.include_synthetic()
tab_mod, tab_auth, tab_run, tab_ml, tab_exp = st.tabs(["Moderation", "Authority responses", "Analytics run", "Train model", "Export"])

# -------------------------------------------------------------------- moderation
with tab_mod:
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, syn)
    queue = df[df["status"] == "new"].sort_values("created_at")
    st.write(f"**{len(queue)}** report(s) awaiting review.")
    for r in queue.head(25).itertuples():
        with st.expander(f"{r.public_id} · {settings.CATEGORIES[r.category]} · severity {r.severity} · {r.created_at:%d %b %H:%M}"):
            if r.description:
                st.text(r.description)
            d = report_service.report_detail(r.public_id)
            for p in (d or {}).get("photos", []):
                path = image_service.image_path(p["file_name"])
                if path.exists():
                    st.image(str(path), width=320)
            note = st.text_input("Note (optional)", key=f"n_{r.public_id}")
            a, b, _ = st.columns([1, 1, 4])
            for col, status, label in ((a, "verified", "Verify"), (b, "rejected", "Reject")):
                if col.button(label, key=f"{status}_{r.public_id}"):
                    try:
                        admin_service.set_status(r.public_id, status, admin_id, note)
                        st.rerun()
                    except report_service.ReportError as exc:
                        st.error(str(exc))
    st.markdown("---")
    st.markdown("**Change status of any report**")
    pid = st.text_input("Report ID", key="chg_id").strip().upper()
    new_status = st.selectbox("New status", ["verified", "resolved", "rejected", "new"], format_func=settings.STATUS_LABELS.get)
    note2 = st.text_input("Note", key="chg_note")
    if st.button("Apply status change"):
        try:
            admin_service.set_status(pid, new_status, admin_id, note2)
            st.success("Status updated.")
        except report_service.ReportError as exc:
            st.error(str(exc))

# ---------------------------------------------------------- authority responses
with tab_auth:
    st.write("Record an authority response **only** when you have evidence (ticket number, email date, letter number). "
             "Without a record, the public sees *No authority response recorded*.")
    pid2 = st.text_input("Report ID", key="auth_id").strip().upper()
    rtype = st.selectbox("Response type", list(settings.AUTHORITY_RESPONSE_LABELS), format_func=settings.AUTHORITY_RESPONSE_LABELS.get)
    ref = st.text_input("Reference (required)", key="auth_ref")
    if st.button("Log authority response", type="primary"):
        try:
            admin_service.log_authority_response(pid2, rtype, ref, admin_id)
            st.success("Logged.")
        except report_service.ReportError as exc:
            st.error(str(exc))

# ------------------------------------------------------------------ analytics run
with tab_run:
    c1, c2 = st.columns(2)
    eps = c1.number_input("eps (m)", 20, 500, settings.DBSCAN_EPS_M, 5)
    ms = c2.number_input("min_samples", 2, 10, settings.DBSCAN_MIN_SAMPLES)
    if st.button("Recompute hotspots and priorities", type="primary"):
        res = run_pipeline(syn, float(eps), int(ms))
        st.session_state["last_run"] = res
        st.success(f"Run {res['run_id']} saved: {res['meta']['n_clusters']} clusters from {res['meta']['n_reports']} reports.")
    res = st.session_state.get("last_run")
    if res is not None and len(res["ranked"]):
        st.markdown("**Weight sensitivity** (each weight shifted by ±10 points)")
        st.dataframe(priority.weight_sensitivity(res["ranked"]), hide_index=True, width="stretch")
        st.caption("Spearman close to 1 and full top-5 overlap mean the ranking is robust to the exact weights.")

# -------------------------------------------------------------------------- model
with tab_ml:
    st.write("Trains the recurrence-risk model with a time-based split and compares it with simple baselines. "
             "It needs several weeks of reports (at least a few hundred training examples).")
    use_syn = st.checkbox("Train on synthetic demo data", value=syn)
    if st.button("Train / re-train model", type="primary"):
        with st.spinner("Building snapshots and training..."):
            try:
                _, card = recurrence.train_from_db(use_syn)
                st.success(f"Done. Selected {card['best_model']}; shown in the app: {'yes' if card['useful'] else 'no (does not beat baselines)'}.")
            except ValueError as exc:
                st.warning(f"Cannot train yet: {exc}")
    st.caption("Results appear under Analytics > Model training. Re-run the analytics afterwards to refresh the rankings.")

# ------------------------------------------------------------------------ export
with tab_exp:
    desc = st.checkbox("Include descriptions (PII-redacted)")
    out = export_service.export_public_df(syn, desc)
    st.write(f"{len(out)} rows. Excludes reporter hashes and photo data; coordinates rounded.")
    st.download_button("Download anonymised CSV", out.to_csv(index=False), "cleanspot_export.csv", "text/csv")
