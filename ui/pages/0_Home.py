import streamlit as st

from analytics import eda
from config import settings
from db.connection import transaction
from db.repositories import admin as admin_repo
from db.repositories import snapshots
from services import report_service
from ui.components import common

syn = common.include_synthetic()
st.title("🌿 CleanSpot")
st.subheader("Community cleanliness intelligence")
st.write("Residents report garbage build-up, overflowing bins and improper dumping. CleanSpot turns those reports "
         "into an evidence-based ranking of where attention is needed most.")
common.synthetic_banner()

df = report_service.public_reports(syn)
k = eda.kpis(df)
with transaction() as conn:
    n_auth = admin_repo.count_authority_responses(conn, syn)
    run = snapshots.latest_run(conn, syn)
    ranked = snapshots.ranked_df(conn, run["id"]) if run else None

c = st.columns(4)
c[0].metric("Reports", k["total"])
c[1].metric("Open", k["open"])
c[2].metric("Marked resolved", k["resolved"], help="Resolved on this platform by the community or a moderator.")
c[3].metric("Authority responses logged", n_auth, help="Only counts responses a moderator recorded with a reference.")

st.markdown('<div class="cs-noaction">Authority responses appear only when a moderator records one with a reference. '
            'No record means none is known, not that none happened.</div>', unsafe_allow_html=True)

st.markdown("### Highest-priority locations right now")
if ranked is not None and len(ranked):
    for r in ranked.head(3).itertuples():
        st.markdown(f"{common.level_badge(r.level)} &nbsp; **{r.label}** · score {r.score:.0f} · "
                    f"{r.n_open} open · confidence {r.confidence}", unsafe_allow_html=True)
    st.caption(common.NO_ACTION_NOTE)
else:
    st.info("No rankings yet. Submit reports on **Report an issue**, then a moderator can refresh the analytics.")

st.markdown("### How to use it")
a, b, c3 = st.columns(3)
a.markdown("**1. Report**\n\nPin the spot, rate severity, add a photo. No account or name needed.")
b.markdown("**2. Confirm**\n\nSee something already reported? Tap *Still there* instead of duplicating it.")
c3.markdown("**3. Prioritise**\n\nHotspots are clustered and scored from severity, frequency, recency and community feedback.")
