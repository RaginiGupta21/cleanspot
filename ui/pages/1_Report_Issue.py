import folium
import streamlit as st
from streamlit_folium import st_folium

from config import settings
from services import geo, report_service
from ui.components import common
from ui.components.maps import base_map

st.title("📝 Report a cleanliness issue")
st.info("**Privacy:** no name, email or account. Photo metadata (including GPS) is removed. "
        "Please don't photograph faces or vehicle number plates.")
common.synthetic_banner()

if "picked" not in st.session_state:
    st.session_state.picked = None

# ------------------------------------------------------------------ step 1: location
st.markdown("#### 1. Mark the location")
st.caption("Click the map exactly where the problem is. Zoom in for accuracy.")
picked = st.session_state.picked
m = base_map(picked or settings.MAP_CENTER, 17 if picked else settings.MAP_ZOOM)
df_open = report_service.public_reports(common.include_synthetic())
df_open = df_open[df_open["status"].isin(settings.OPEN_STATUSES)].head(200)
for r in df_open.itertuples():
    folium.CircleMarker([r.latitude, r.longitude], radius=4, color="#888", fill=True, fill_opacity=0.6,
                        tooltip=r.public_id).add_to(m)
if picked:
    folium.Marker(list(picked), tooltip="Selected location", icon=folium.Icon(color="red", icon="trash", prefix="fa")).add_to(m)
out = st_folium(m, height=380, key="picker", returned_objects=["last_clicked"], use_container_width=True)
click = (out or {}).get("last_clicked")
if click:
    new = (round(click["lat"], 6), round(click["lng"], 6))
    if new != st.session_state.picked:
        st.session_state.picked = new
        st.rerun()


def _use_manual():
    try:
        st.session_state.picked = (round(float(st.session_state.m_lat), 6), round(float(st.session_state.m_lon), 6))
    except ValueError:
        st.session_state.manual_err = True


with st.expander("Or type coordinates (e.g. copied from your phone's map app)"):
    c1, c2 = st.columns(2)
    c1.text_input("Latitude", key="m_lat")
    c2.text_input("Longitude", key="m_lon")
    st.button("Use these coordinates", on_click=_use_manual)
    if st.session_state.pop("manual_err", False):
        st.error("Coordinates must be numbers.")

picked = st.session_state.picked
if picked:
    st.success(f"Selected: {picked[0]:.5f}, {picked[1]:.5f}")
    if not geo.in_bbox(picked[0], picked[1], settings.BBOX):
        st.error("This point is outside the pilot area.")
    nearby = report_service.nearby_open(picked[0], picked[1], common.include_synthetic())
    if nearby:
        ids = ", ".join(f"{n['public_id']} ({n['distance_m']} m)" for n in nearby[:5])
        st.warning(f"{len(nearby)} open report(s) within {settings.NEARBY_WARN_RADIUS_M} m: {ids}. "
                   "If it's the same problem, open it in the **Issue tracker** and tap *Still there* instead. "
                   "Submit a new report only for a different issue.")
else:
    st.caption("No location selected yet.")

# -------------------------------------------------------------------- step 2: details
st.markdown("#### 2. Describe the issue")
with st.form("report_form", clear_on_submit=True):
    category = st.selectbox("Category", list(settings.CATEGORIES), format_func=settings.CATEGORIES.get)
    severity = st.select_slider("Severity", options=list(settings.SEVERITY_LABELS),
                                format_func=lambda s: f"{s} · {settings.SEVERITY_LABELS[s]}", value=2)
    with st.expander("Severity guide"):
        for s, txt in settings.SEVERITY_GUIDE.items():
            st.markdown(f"**{s} · {settings.SEVERITY_LABELS[s]}**: {txt}")
    label = st.text_input("Landmark or street (optional)", max_chars=120, placeholder="e.g. Near the bus stand, Gate 2")
    description = st.text_area("What's the problem? (optional)", max_chars=settings.MAX_DESCRIPTION_CHARS,
                               placeholder="Don't include names or phone numbers.")
    photo = st.file_uploader("Photo (JPG or PNG, up to 5 MB). Photos make verification possible.", type=["jpg", "jpeg", "png"])
    consent = st.checkbox("I understand my report and photo may be shown publicly, without my name.")
    submitted = st.form_submit_button("Submit report", type="primary")

if submitted:
    pk = st.session_state.picked
    if not consent:
        st.error("Please tick the consent box.")
    elif pk is None:
        st.error("Pick the location on the map first.")
    else:
        try:
            pid = report_service.submit_report(
                token=common.get_token(), category=category, severity=severity, description=description,
                latitude=pk[0], longitude=pk[1], location_label=label,
                photo_bytes=photo.getvalue() if photo else None)
            st.session_state.picked = None
            st.success(f"Report submitted. Your reference is **{pid}**.")
            st.info("A moderator will review it. Submitting a report does **not** notify or assign any authority.")
        except report_service.ReportError as exc:
            st.error(str(exc))
