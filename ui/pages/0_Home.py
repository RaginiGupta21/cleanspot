import streamlit as st

from analytics import eda
from db.connection import transaction
from db.repositories import authority as authority_repo
from db.repositories import snapshots
from services import report_service
from services.rbac import can
from ui.components import common, tour
from ui.components.auth_ui import current_actor
from ui.components.layout import callout, cards, footer, link, page_header

actor = current_actor()
syn = common.include_synthetic()
page_header("Keep your neighbourhood clean, with evidence",
            "Report garbage build-up, overflowing bins and illegal dumping. CleanSpot groups reports into hotspots and ranks "
            "where attention is needed most.", eyebrow="Community cleanliness intelligence")
common.synthetic_banner()
tour.render(f"home-{actor.role}", tour.home_steps(actor))
if "notice" in st.session_state:
    st.info(st.session_state.pop("notice"))

if actor.is_guest:
    callout("New here? Read the 2-minute guide first. You can report a problem without creating an account.", "info")
    c = st.columns([1, 1, 1, 3])
    link("ui/pages/1_Guide.py", "Read the guide", c[0])
    link("ui/pages/2_Report_Issue.py", "Report an issue", c[1])
    link("ui/pages/10_Account.py", "Sign in", c[2])

df = report_service.public_reports(syn)
k = eda.kpis(df)
with transaction() as conn:
    n_auth = authority_repo.count_all(conn, syn)
    run = snapshots.latest_run(conn, syn)
    ranked = snapshots.ranked_df(conn, run["id"]) if run else None

c = st.columns(4)
c[0].metric("Reports", k["total"])
c[1].metric("Open", k["open"])
c[2].metric("Marked resolved", k["resolved"], help="Resolved on this platform by the community or a moderator.")
c[3].metric("Official responses logged", n_auth, help="Counts only responses recorded by government accounts with a reference.")
callout("Official responses appear only when a government account records one with a reference. "
        "No record means none is known, not that none happened.", "neutral")

st.markdown("### How it works")
cards([("Report", "Search an address or drop a pin, rate the severity and add a photo. No account needed."),
       ("Confirm", "See something already reported? Confirm it instead of duplicating it. Confirmations raise its priority."),
       ("Cluster", "Nearby reports are grouped into hotspots automatically using density-based clustering."),
       ("Prioritise", "Each hotspot gets a transparent score from severity, frequency, recency and community feedback.")],
      numbered=True)

st.markdown("### Highest-priority locations right now")
if ranked is not None and len(ranked):
    for r in ranked.head(3).itertuples():
        st.markdown(f"{common.level_badge(r.level)} &nbsp; **{r.label}** &nbsp;|&nbsp; score {r.score:.0f} &nbsp;|&nbsp; "
                    f"{r.n_open} open &nbsp;|&nbsp; confidence {r.confidence}", unsafe_allow_html=True)
    st.caption(common.NO_ACTION_NOTE)
    link("ui/pages/5_Priority_Rankings.py", "See the full ranking")
else:
    st.info("No rankings yet. They appear after reports are submitted and analytics are computed.")

st.markdown("### Who uses CleanSpot")
cards([("Citizens", "Report and confirm problems, anonymously or with an optional account to track your own reports."),
       ("Government staff", "Review the priority queue and record official responses with a reference, so the public sees real action."),
       ("Analysts", "Explore trends, hotspot detection and model results, and export anonymised data."),
       ("Administrators", "Moderate reports, manage staff accounts and review the audit log.")])
footer()
