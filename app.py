"""CleanSpot entry point:  streamlit run app.py"""
from __future__ import annotations

import streamlit as st

from config import settings
from db.connection import transaction
from db.migrations import init_db
from db.repositories import reports as report_repo
from ui.components.common import inject_css

st.set_page_config(page_title=f"{settings.APP_NAME} · Community Cleanliness Intelligence", page_icon="🌿", layout="wide")


@st.cache_resource
def _bootstrap() -> bool:
    init_db()
    return True


_bootstrap()
inject_css()

PAGES = [
    ("ui/pages/0_Home.py", "Home", "🏠"),
    ("ui/pages/1_Report_Issue.py", "Report an issue", "📝"),
    ("ui/pages/2_Issue_Tracker.py", "Issue tracker", "🔎"),
    ("ui/pages/3_Cleanliness_Map.py", "Cleanliness map", "🗺️"),
    ("ui/pages/4_Priority_Rankings.py", "Priority rankings", "📊"),
    ("ui/pages/5_Analytics.py", "Analytics", "📈"),
    ("ui/pages/6_Admin.py", "Admin", "🔐"),
    ("ui/pages/7_Methodology.py", "Methodology", "📖"),
]
# Only register pages that exist, so the app also runs at every development phase.
pages = [st.Page(p, title=t, icon=i) for p, t, i in PAGES if (settings.BASE_DIR / p).exists()]

with transaction() as _conn:
    _has_syn = report_repo.count_synthetic(_conn) > 0
if _has_syn:
    st.sidebar.toggle("Include synthetic demo data", key="include_synthetic",
                      help="Synthetic reports are generated for testing. They are hidden by default.")
else:
    st.session_state["include_synthetic"] = False
st.sidebar.caption("CleanSpot never implies an authority has acted. Authority responses appear only when a "
                   "moderator logs them with a reference.")

st.navigation(pages).run()
