"""CleanSpot entry point:  streamlit run app.py"""
from __future__ import annotations

import html

import streamlit as st

from config.secrets_bridge import apply_streamlit_secrets

apply_streamlit_secrets()                      # hosted secrets -> environment variables, BEFORE settings is imported

from config import settings
from db.connection import transaction
from db.migrations import init_db
from db.repositories import reports as report_repo
from services import demo_data
from services.rbac import can
from ui.components.auth_ui import current_actor, sign_out
from ui.components import tour
from ui.components.theme import apply_theme

st.set_page_config(page_title=f"{settings.APP_NAME} | Community cleanliness intelligence",
                   page_icon=str(settings.BASE_DIR / "assets" / "favicon.png"), layout="wide")


@st.cache_resource(show_spinner="Preparing CleanSpot for its first start. This takes a moment...")
def _bootstrap() -> bool:
    """Runs once per server start: create the database, the first administrator (if configured), and the demo data (demo mode only)."""
    init_db()
    demo_data.ensure_bootstrap_admin()
    demo_data.ensure_demo_environment()
    demo_data.start_background_training()
    return True


_bootstrap()
apply_theme()
st.logo(str(settings.BASE_DIR / "assets" / "wordmark.png"), icon_image=str(settings.BASE_DIR / "assets" / "logo.png"), size="large")
actor = current_actor()


def page(path: str, title: str, icon: str):
    return st.Page(path, title=title, icon=icon) if (settings.BASE_DIR / path).exists() else None


def pick(*items):
    return [p for p in items if p is not None]


home = page("ui/pages/0_Home.py", "Home", ":material/home:")
guide = page("ui/pages/1_Guide.py", "How it works", ":material/menu_book:")
report = page("ui/pages/2_Report_Issue.py", "Report an issue", ":material/edit_location_alt:")
tracker = page("ui/pages/3_Issue_Tracker.py", "Issue tracker", ":material/manage_search:")
cmap = page("ui/pages/4_Cleanliness_Map.py", "Cleanliness map", ":material/map:")
rank = page("ui/pages/5_Priority_Rankings.py", "Priority rankings", ":material/leaderboard:")
analytics = page("ui/pages/6_Analytics.py", "Analytics", ":material/insights:")
authority = page("ui/pages/7_Authority_Portal.py", "Authority portal", ":material/account_balance:")
admin = page("ui/pages/8_Administration.py", "Administration", ":material/admin_panel_settings:")
method = page("ui/pages/9_Methodology.py", "Methodology", ":material/science:")
account = page("ui/pages/10_Account.py", "Account" if not actor.is_guest else "Sign in", ":material/person:")

if actor.must_change_password:                                  # forced password change before anything else
    nav = {"Account": pick(account)}
    st.sidebar.warning("Please set a new password to continue.")
else:
    nav = {"Overview": pick(home, guide)}
    nav["Community"] = pick(*([report] if can(actor, "report.create") else []), tracker, cmap, rank)
    insights = pick(*([analytics] if can(actor, "analytics.view") else []), method)
    nav["Insights"] = insights
    staff = pick(*([authority] if can(actor, "authority.respond") else []), *([admin] if can(actor, "report.moderate") else []))
    if staff:
        nav["Staff"] = staff
    nav["Account"] = pick(account)

# sidebar: who is signed in
with st.sidebar:
    if not actor.is_guest:
        org = f" | {html.escape(actor.organisation)}" if actor.organisation else ""
        st.markdown(f'<div class="cs-user"><div class="n">{html.escape(actor.label)}</div>'
                    f'<div class="r">{html.escape(settings.ROLE_LABELS[actor.role])}{org}</div></div>', unsafe_allow_html=True)
        if st.button("Sign out", key="sb_signout", width="stretch"):
            sign_out()
            st.rerun()
    else:
        st.markdown('<div class="cs-user"><div class="n">Browsing as guest</div><div class="r">You can report without an account</div></div>',
                    unsafe_allow_html=True)
    st.button("Take the guided tour", key="sb_tour", on_click=tour.request_replay, width="stretch", icon=":material/help:",
              help="Highlights the main boxes to click on this page.")
    with transaction() as _conn:
        _has_syn = report_repo.count_synthetic(_conn) > 0
        _n_real = report_repo.count_all(_conn, False)
    if _has_syn and (_n_real == 0 or settings.DEMO_MODE):
        st.session_state.setdefault("include_synthetic", True)      # a demo-only database (or a public demo) opens with demo data on
    if settings.DEMO_MODE:
        st.caption("Public demo. Data is synthetic or temporary and resets when the app restarts. Please do not enter personal information.")
    if _has_syn:
        st.toggle("Include demo data", key="include_synthetic",
                  help="Demo data is synthetic and is hidden by default.")
    else:
        st.session_state["include_synthetic"] = False

st.navigation(nav).run()
