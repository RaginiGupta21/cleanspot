import pandas as pd
import streamlit as st

from config import settings
from db.connection import transaction
from db.repositories import reports as repo
from services import admin_service, image_service, report_service, user_service
from services.rbac import PermissionDenied
from ui.components import common, tour
from ui.components.auth_ui import guard
from ui.components.layout import callout, flash, footer, page_header

actor = guard("report.moderate", "Administration is for administrator accounts only.")
page_header("Administration", "Moderate reports, manage accounts and review the audit log.", eyebrow="Administrator")
syn = common.include_synthetic()
tour.render("admin", tour.ADMIN_STEPS)
tab_mod, tab_fwd, tab_users, tab_audit = st.tabs(["Moderation", "Forward to authority", "Users", "Audit log"])

# ------------------------------------------------------------------ moderation
with tab_mod:
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, syn)
    queue = df[df["status"] == "new"].sort_values("created_at")
    st.write(f"**{len(queue)}** report(s) awaiting review.")
    for r in queue.head(25).itertuples():
        with st.expander(f"{r.public_id} | {settings.CATEGORIES[r.category]} | severity {r.severity} | {r.created_at:%d %b %H:%M}"):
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
                        admin_service.set_status(actor, r.public_id, status, note)
                        flash(f"{r.public_id} is now {settings.STATUS_LABELS[status].lower()}.")
                        st.rerun()
                    except (report_service.ReportError, PermissionDenied) as exc:
                        st.error(str(exc))
    st.markdown("---")
    st.markdown("**Change the status of any report**")
    pid = st.text_input("Report ID", key="chg_id").strip().upper()
    new_status = st.selectbox("New status", ["verified", "resolved", "rejected", "new"], format_func=settings.STATUS_LABELS.get)
    note2 = st.text_input("Note", key="chg_note")
    if st.button("Apply status change"):
        try:
            admin_service.set_status(actor, pid, new_status, note2)
            st.success("Status updated.")
        except (report_service.ReportError, PermissionDenied) as exc:
            st.error(str(exc))

# -------------------------------------------------------------------- forwarding
with tab_fwd:
    callout("Use this only when you have actually forwarded a report to an authority. Acknowledgements and actions can be "
            "recorded only by government accounts.", "warn")
    pid2 = st.text_input("Report ID", key="fwd_id").strip().upper()
    ref = st.text_input("Reference (email date, ticket number...)", key="fwd_ref")
    if st.button("Record forwarding", type="primary"):
        try:
            admin_service.log_authority_response(actor, pid2, "forwarded", ref)
            st.success("Recorded.")
        except (report_service.ReportError, PermissionDenied) as exc:
            st.error(str(exc))

# ------------------------------------------------------------------------ users
with tab_users:
    st.markdown("**Create a staff account**")
    with st.form("new_staff", clear_on_submit=True):
        c1, c2 = st.columns(2)
        un = c1.text_input("Username")
        role = c2.selectbox("Role", ["authority", "analyst", "admin"], format_func=lambda r: settings.ROLE_LABELS[r])
        dn = c1.text_input("Display name")
        org = c2.text_input("Organisation or department", help="Required for government accounts. Shown beside their responses.")
        go = st.form_submit_button("Create account", type="primary")
    if go:
        try:
            pw = user_service.create_staff(actor, un, role, dn, org)
            callout("Account created. Give this temporary password to the person securely. It is shown only once and must be "
                    "changed at first sign-in.", "warn")
            st.code(pw)
        except (ValueError, PermissionDenied) as exc:
            st.error(str(exc))
    st.markdown("**All accounts**")
    users = user_service.list_users(actor)
    if not users:
        st.info("No accounts yet.")
        users_df = pd.DataFrame()
    else:
        udf = pd.DataFrame(users)
        udf["is_active"] = udf["is_active"].map({1: "yes", 0: "no"})
        st.dataframe(udf[["id", "username", "role", "display_name", "organisation", "is_active", "last_login_at"]].rename(columns={
            "id": "ID", "username": "Username", "role": "Role", "display_name": "Name", "organisation": "Organisation",
            "is_active": "Active", "last_login_at": "Last sign-in"}), hide_index=True, width="stretch")
    c1, c2, c3 = st.columns([2, 1, 1])
    target = c1.selectbox("Account", [u["id"] for u in users], format_func=lambda i: next(u["username"] for u in users if u["id"] == i))
    if c2.button("Toggle active", disabled=not users):
        t = next(u for u in users if u["id"] == target)
        try:
            user_service.set_active(actor, target, not bool(t["is_active"]))
            flash(f"{t['username']} is now {'inactive' if t['is_active'] else 'active'}.")
            st.rerun()
        except (ValueError, PermissionDenied) as exc:
            st.error(str(exc))
    if c3.button("Reset password", disabled=not users):
        try:
            st.code(user_service.reset_password(actor, target))
            st.caption("Temporary password, shown once.")
        except (ValueError, PermissionDenied) as exc:
            st.error(str(exc))

# ------------------------------------------------------------------------ audit
with tab_audit:
    st.caption("Newest first. This log records sign-ins, moderation, account changes, analytics runs and authority responses.")
    log = pd.DataFrame(user_service.audit_log(actor, 300))
    if log.empty:
        st.info("Nothing recorded yet.")
    else:
        st.dataframe(log[["created_at", "actor_name", "actor_role", "action", "target", "detail"]], hide_index=True, width="stretch")
footer()
