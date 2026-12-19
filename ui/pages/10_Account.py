import streamlit as st

from config import settings
from services import auth, demo_data, report_service
from services.rbac import can
from ui.components import common, tour
from ui.components.auth_ui import current_actor, sign_in, sign_out
from ui.components.layout import callout, footer, page_header

actor = current_actor()
page_header("Account", "Sign in, create a citizen account, or manage your password.", eyebrow="Access")
if "notice" in st.session_state:
    st.info(st.session_state.pop("notice"))

# ----------------------------------------------------------------- signed in
if not actor.is_guest:
    st.markdown(f"**{actor.label}**  &nbsp; {common.badge(settings.ROLE_LABELS[actor.role], '#0f766e')}", unsafe_allow_html=True)
    if actor.organisation:
        st.caption(f"Organisation: {actor.organisation}")
    if actor.must_change_password:
        callout("Your password is temporary. Choose a new one to continue.", "warn")
    if "fresh_recovery" in st.session_state:
        callout("Account created. Save this recovery code now. It is shown only once and is the only way to reset a forgotten password.", "warn")
        st.code(st.session_state["fresh_recovery"])
        if st.button("I have saved my recovery code"):
            st.session_state.pop("fresh_recovery")
            st.rerun()

    st.markdown("#### Change password")
    with st.form("pw_form", clear_on_submit=True):
        old = st.text_input("Current password", type="password")
        new = st.text_input(f"New password (at least {settings.MIN_PASSWORD_LEN[actor.role]} characters)", type="password")
        new2 = st.text_input("Repeat new password", type="password")
        go = st.form_submit_button("Change password", type="primary")
    if go:
        if new != new2:
            st.error("The two new passwords do not match.")
        else:
            try:
                auth.change_password(actor, old, new)
                st.success("Password changed.")
                if actor.must_change_password:
                    sign_out()
                    st.session_state["notice"] = "Password updated. Please sign in with your new password."
                    st.rerun()
            except (auth.AuthError, auth.WeakPassword) as exc:
                st.error(str(exc))

    if can(actor, "report.view_own"):
        st.markdown("#### My reports")
        mine = report_service.my_reports(common.identity_key())
        if mine.empty:
            st.info("You have not submitted any reports yet.")
        else:
            view = mine[["public_id", "category", "severity", "status", "created_at"]].copy()
            view["category"] = view["category"].map(settings.CATEGORIES)
            view["status"] = view["status"].map(settings.STATUS_LABELS)
            st.dataframe(view.rename(columns={"public_id": "Reference", "category": "Category", "severity": "Severity",
                                              "status": "Status", "created_at": "Reported"}), hide_index=True, width="stretch")
    st.divider()
    if st.button("Sign out"):
        sign_out()
        st.rerun()
    footer()
    st.stop()

# ----------------------------------------------------------------- guest
tour.render("account-guest", tour.ACCOUNT_GUEST_STEPS)
tab_in, tab_new, tab_forgot = st.tabs(["Sign in", "Create citizen account", "Forgot password"])
with tab_in:
    st.caption("Citizens, government staff, analysts and administrators all sign in here. You will see only what your role allows.")
    with st.form("login_form"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        go = st.form_submit_button("Sign in", type="primary")
    if go:
        try:
            sign_in(auth.authenticate(u, p))
            st.rerun()
        except auth.AccountLocked as exc:
            st.error(str(exc))
        except auth.AuthError as exc:
            st.error(str(exc))
    st.caption("Staff accounts are created by an administrator. They cannot be self-registered.")
    if settings.DEMO_MODE:
        with st.expander("Try the demo: accounts for every role"):
            st.caption("This is a public demo, so these logins are public. They exist only here and reset when the app restarts.")
            st.table({"Role": [settings.ROLE_LABELS[a[2]] for a in demo_data.DEMO_ACCOUNTS],
                      "Username": [a[0] for a in demo_data.DEMO_ACCOUNTS], "Password": [a[1] for a in demo_data.DEMO_ACCOUNTS]})

with tab_new:
    callout("A citizen account is optional. It needs only a username and password (no email or phone). "
            "It lets you see your own reports in one place. You can always report as a guest.", "neutral")
    with st.form("register_form"):
        ru = st.text_input("Choose a username", help="3-30 characters: letters, numbers, dot, dash or underscore.")
        rn = st.text_input("Display name (optional)")
        rp = st.text_input(f"Password (at least {settings.MIN_PASSWORD_LEN['citizen']} characters)", type="password")
        rp2 = st.text_input("Repeat password", type="password")
        go = st.form_submit_button("Create account", type="primary")
    if go:
        if rp != rp2:
            st.error("The two passwords do not match.")
        else:
            try:
                new_actor, code = auth.register_citizen(ru, rp, rn)
                st.session_state["fresh_recovery"] = code
                sign_in(new_actor)
                st.rerun()
            except (ValueError, auth.WeakPassword) as exc:
                st.error(str(exc))

with tab_forgot:
    st.caption("Citizen accounts only. Use the recovery code you saved at sign-up. Staff should ask an administrator for a reset.")
    with st.form("recover_form"):
        fu = st.text_input("Username", key="fu")
        fc = st.text_input("Recovery code", placeholder="XXXX-XXXX-XXXX")
        fp = st.text_input("New password", type="password")
        go = st.form_submit_button("Reset password", type="primary")
    if go:
        try:
            new_code = auth.reset_with_recovery(fu, fc, fp)
            st.success("Password reset. Save your NEW recovery code, then sign in:")
            st.code(new_code)
        except (auth.AuthError, auth.WeakPassword) as exc:
            st.error(str(exc))
footer()
