"""Location picker: find a place by typed address, by pin on the map, or by coordinates.

The chosen point lives in st.session_state: picked = (lat, lon), picked_label = short place name.
"""
from __future__ import annotations

import folium
import streamlit as st
from streamlit_folium import st_folium

from config import settings
from services import geo, geocoding
from ui.components.maps import base_map


def _set(lat: float, lon: float, label: str | None = None) -> None:
    st.session_state.picked = (round(lat, 6), round(lon, 6))
    st.session_state.picked_label = label or ""


def _use_result() -> None:
    results = st.session_state.get("geo_results") or []
    idx = st.session_state.get("geo_choice", 0)
    if 0 <= idx < len(results):
        r = results[idx]
        _set(r["lat"], r["lon"], r["short"])


def _use_manual() -> None:
    try:
        lat, lon = float(st.session_state.m_lat), float(st.session_state.m_lon)
    except (TypeError, ValueError):
        st.session_state.manual_err = "Coordinates must be numbers, for example 28.6139 and 77.2090."
        return
    if not geo.in_bbox(lat, lon, settings.BBOX):
        st.session_state.manual_err = "Those coordinates are outside the pilot area."
        return
    _set(lat, lon)


def render(open_reports=None) -> tuple[float, float] | None:
    """Draw the three ways of choosing a location and return the picked point (or None)."""
    st.session_state.setdefault("picked", None)
    st.session_state.setdefault("picked_label", "")
    tab_addr, tab_map, tab_coord = st.tabs(["Search by address", "Place on map", "Enter coordinates"])

    # ---------------------------------------------------------------- address
    with tab_addr:
        st.caption("Type a street, landmark or area. Adding the locality helps, for example "
                   "\"Gate 2, Central Market, Karol Bagh\".")
        with st.form("addr_form", border=False):
            q = st.text_input("Address or landmark", key="addr_query", placeholder="Street, landmark, area")
            go = st.form_submit_button("Find location", type="primary")
        if go:
            try:
                with st.spinner("Searching..."):
                    st.session_state.geo_results = geocoding.search(q)
                if not st.session_state.geo_results:
                    st.warning("No match inside the pilot area. Try adding the locality, or place the pin on the map.")
            except geocoding.GeocodingError as exc:
                st.session_state.geo_results = []
                st.warning(str(exc))
        results = st.session_state.get("geo_results") or []
        if results:
            st.radio("Select the best match", list(range(len(results))), key="geo_choice",
                     format_func=lambda i: results[i]["label"][:120])
            st.button("Use this location", on_click=_use_result, type="primary", key="use_geo")
        st.caption("Address search uses OpenStreetMap. The text you type is sent to that service to find coordinates; "
                   "CleanSpot stores only the coordinates and a short place name.")

    # --------------------------------------------------------------------- map
    with tab_map:
        st.caption("Click the exact spot. Zoom in for accuracy. You can also fine-tune a location found by address.")
        picked = st.session_state.picked
        m = base_map(picked or settings.MAP_CENTER, 18 if picked else settings.MAP_ZOOM)
        if open_reports is not None:
            for r in open_reports.itertuples():
                folium.CircleMarker([r.latitude, r.longitude], radius=4, color="#7a8791", fill=True, fill_opacity=.6,
                                    tooltip=r.public_id).add_to(m)
        if picked:
            folium.Marker(list(picked), tooltip="Selected location", icon=folium.Icon(color="red", icon="map-marker", prefix="fa")).add_to(m)
        out = st_folium(m, height=380, key="picker", returned_objects=["last_clicked"], use_container_width=True)
        click = (out or {}).get("last_clicked")
        if click:
            pt = (round(click["lat"], 6), round(click["lng"], 6))
            if pt != st.session_state.get("last_click_seen"):          # act on each click once, never replay an old one
                st.session_state["last_click_seen"] = pt
                if geo.in_bbox(pt[0], pt[1], settings.BBOX):
                    label = None
                    if settings.GEOCODER != "off":
                        with st.spinner("Looking up the street name..."):
                            label = geocoding.reverse(pt[0], pt[1])
                    _set(pt[0], pt[1], label)
                    st.rerun()
                else:
                    st.warning("That point is outside the pilot area.")

    # ------------------------------------------------------------- coordinates
    with tab_coord:
        st.caption("Paste coordinates from your phone's map app (touch and hold a spot, then copy).")
        c1, c2 = st.columns(2)
        c1.text_input("Latitude", key="m_lat", placeholder="28.6139")
        c2.text_input("Longitude", key="m_lon", placeholder="77.2090")
        st.button("Use these coordinates", on_click=_use_manual, key="use_manual")
        err = st.session_state.pop("manual_err", None)
        if err:
            st.error(err)

    picked = st.session_state.picked
    if picked:
        label = st.session_state.get("picked_label")
        callout_text = f"Selected location: {picked[0]:.5f}, {picked[1]:.5f}" + (f" ({label})" if label else "")
        st.success(callout_text)
        c = st.columns([1, 4])
        if c[0].button("Clear", key="clear_pick"):
            st.session_state.picked, st.session_state.picked_label = None, ""
            st.rerun()
    else:
        st.info("No location selected yet. Use any of the three options above.")
    return st.session_state.picked
