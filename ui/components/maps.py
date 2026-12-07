"""Folium map builders. All user text is HTML-escaped before it reaches a popup."""
from __future__ import annotations

import html

import folium
import pandas as pd
from folium.plugins import HeatMap, MarkerCluster

from config import settings
from ui.components.common import LEVEL_COLORS, SEVERITY_COLORS


def base_map(center=None, zoom=None) -> folium.Map:
    return folium.Map(location=list(center or settings.MAP_CENTER), zoom_start=zoom or settings.MAP_ZOOM,
                      tiles="OpenStreetMap", control_scale=True)


def _popup(r) -> folium.Popup:
    body = (f"<b>{html.escape(r.public_id)}</b><br>{html.escape(settings.CATEGORIES.get(r.category, r.category))}"
            f"<br>Severity: {html.escape(settings.SEVERITY_LABELS.get(int(r.severity), ''))}"
            f"<br>Status: {html.escape(settings.STATUS_LABELS.get(r.status, r.status))}")
    if r.location_label:
        body += f"<br>{html.escape(str(r.location_label))}"
    return folium.Popup(body, max_width=240)


def add_markers(m: folium.Map, df: pd.DataFrame, cluster: bool = True) -> None:
    parent = MarkerCluster(name="Reports").add_to(m) if cluster else m
    for r in df.itertuples():
        folium.CircleMarker([r.latitude, r.longitude], radius=7, color="#333", weight=1, fill=True,
                            fill_color=SEVERITY_COLORS.get(int(r.severity), "#666"), fill_opacity=0.85,
                            popup=_popup(r), tooltip=f"{r.public_id}").add_to(parent)


def add_heat(m: folium.Map, df: pd.DataFrame) -> None:
    if df.empty:
        return
    pts = [[r.latitude, r.longitude, r.severity / 4] for r in df.itertuples()]
    HeatMap(pts, radius=22, blur=18, name="Heatmap").add_to(m)


def add_hotspots(m: folium.Map, ranked: pd.DataFrame) -> None:
    for r in ranked.itertuples():
        color = LEVEL_COLORS.get(r.level, "#666")
        tip = (f"{html.escape(str(r.label))}: {r.level} ({r.score:.0f}/100), "
               f"{r.n_open} open report{'s' if r.n_open != 1 else ''}")
        folium.Circle([r.centroid_lat, r.centroid_lon], radius=max(float(r.radius_m), 25), color=color, weight=2,
                      fill=True, fill_opacity=0.2, tooltip=tip).add_to(m)


def fit(m: folium.Map, df: pd.DataFrame) -> None:
    if len(df) > 1:
        m.fit_bounds([[df.latitude.min(), df.longitude.min()], [df.latitude.max(), df.longitude.max()]])
