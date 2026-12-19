import streamlit as st

from config import settings
from services import report_service
from services.rbac import can
from ui.components import common, location_picker, tour
from ui.components.auth_ui import current_actor
from ui.components.layout import callout, footer, page_header

actor = current_actor()
page_header("Report a cleanliness issue", "It takes about a minute. No account is needed.", eyebrow="Community")
common.synthetic_banner()
tour.render("report", tour.REPORT_STEPS)

if not can(actor, "report.create"):
    callout("Staff accounts cannot submit community reports. This keeps community evidence separate from institutional action. "
            "To report a problem, sign out and use a guest session, or sign in with a citizen account.", "warn")
    st.stop()

callout("Privacy: no name or email is collected. Photo metadata, including GPS, is removed. "
        "Please do not photograph faces or vehicle number plates.", "neutral")
if actor.is_guest:
    st.caption("Reporting as a guest. A citizen account lets you track your own reports across visits.")
else:
    st.caption(f"Reporting as {actor.label} (citizen account).")

# ------------------------------------------------------------ step 1: location
st.markdown("#### Step 1: Where is the problem?")
df_open = report_service.public_reports(common.include_synthetic())
df_open = df_open[df_open["status"].isin(settings.OPEN_STATUSES)].head(200)
picked = location_picker.render(df_open)

if picked:
    nearby = report_service.nearby_open(picked[0], picked[1], common.include_synthetic())
    if nearby:
        ids = ", ".join(f"{n['public_id']} ({n['distance_m']} m)" for n in nearby[:5])
        callout(f"{len(nearby)} open report(s) already within {settings.NEARBY_WARN_RADIUS_M} m: {ids}. If it is the same problem, "
                "open it in the Issue tracker and press 'Still there' instead. Submit a new report only for a different issue.", "warn")

# ------------------------------------------------------------ step 2: details
st.markdown("#### Step 2: Describe the problem")
if st.session_state.get("landmark_for") != picked:                     # prefill the landmark when the location changes
    st.session_state["landmark"] = st.session_state.get("picked_label", "")
    st.session_state["landmark_for"] = picked
with st.form("report_form", clear_on_submit=True):
    category = st.selectbox("Category", list(settings.CATEGORIES), format_func=settings.CATEGORIES.get)
    severity = st.select_slider("Severity", options=list(settings.SEVERITY_LABELS),
                                format_func=lambda s: f"{s} - {settings.SEVERITY_LABELS[s]}", value=2)
    with st.expander("What do the severity levels mean?"):
        for s, txt in settings.SEVERITY_GUIDE.items():
            st.markdown(f"**{s} - {settings.SEVERITY_LABELS[s]}:** {txt}")
    label = st.text_input("Landmark or street (optional)", key="landmark", max_chars=120,
                          placeholder="e.g. Near the bus stand, Gate 2")
    description = st.text_area("Anything else we should know? (optional)", max_chars=settings.MAX_DESCRIPTION_CHARS,
                               placeholder="Please do not include names or phone numbers.")
    if settings.DEMO_MODE:
        photo = None
        st.caption("Photo upload is switched off in the public demo. On a real deployment, photos make verification possible.")
    else:
        photo = st.file_uploader("Photo (JPG or PNG, up to 5 MB). Photos make verification possible.", type=["jpg", "jpeg", "png"])
    consent = st.checkbox("I understand my report and photo may be shown publicly, without my name.")
    submitted = st.form_submit_button("Submit report", type="primary")

if submitted:
    pk = st.session_state.picked
    if not consent:
        st.error("Please tick the consent box.")
    elif pk is None:
        st.error("Choose the location in Step 1 first.")
    else:
        try:
            pid = report_service.submit_report(
                token=common.identity_key(), category=category, severity=severity, description=description,
                latitude=pk[0], longitude=pk[1], location_label=label,
                photo_bytes=photo.getvalue() if photo else None)
            st.session_state.picked, st.session_state.picked_label = None, ""
            callout(f"Report submitted. Your reference is {pid}. Keep it to track the report in the Issue tracker.", "ok")
            callout("A moderator will review it. Submitting a report does not notify or assign any authority.", "neutral")
        except report_service.ReportError as exc:
            st.error(str(exc))
footer()
