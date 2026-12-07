"""Shared UI helpers: styling, badges, anonymous session token, disclaimers."""
from __future__ import annotations

import html

import streamlit as st

from config import settings
from services import privacy

LEVEL_COLORS = {"Critical": "#c0392b", "High": "#d9731a", "Medium": "#b8860b", "Low": "#2e8b57"}
SEVERITY_COLORS = {1: "#2e8b57", 2: "#d4a017", 3: "#d9731a", 4: "#c0392b"}
STATUS_COLORS = {"new": "#6c757d", "verified": "#2c6fbb", "resolved": "#2e8b57", "rejected": "#999999"}

NO_ACTION_NOTE = ("Priority shows where community evidence suggests attention is needed. "
                  "It does **not** mean any authority has been notified or has acted.")


def inject_css() -> None:
    st.markdown("""
    <style>
      .block-container {padding-top: 2rem; max-width: 1200px;}
      .cs-badge {display:inline-block; padding:2px 10px; border-radius:999px; color:#fff;
                 font-size:0.8rem; font-weight:600; letter-spacing:.2px;}
      .cs-muted {color:#5b6b63; font-size:0.9rem;}
      .cs-card {border:1px solid #d7e3db; border-radius:10px; padding:14px 16px; background:#f7fbf8;}
      .cs-noaction {border-left:4px solid #8a9a92; padding:6px 12px; background:#f1f4f2; border-radius:4px;}
    </style>""", unsafe_allow_html=True)


def badge(text: str, color: str) -> str:
    return f'<span class="cs-badge" style="background:{color}">{html.escape(str(text))}</span>'


def level_badge(level: str) -> str:
    return badge(level, LEVEL_COLORS.get(level, "#666"))


def status_badge(status: str) -> str:
    return badge(settings.STATUS_LABELS.get(status, status), STATUS_COLORS.get(status, "#666"))


def get_token() -> str:
    """Anonymous per-session token. Only its salted hash is ever stored."""
    if "anon_token" not in st.session_state:
        st.session_state["anon_token"] = privacy.new_token()
    return st.session_state["anon_token"]


def include_synthetic() -> bool:
    return bool(st.session_state.get("include_synthetic", False))


def synthetic_banner() -> None:
    if include_synthetic():
        st.warning("Demo mode: results include **synthetic** data, not real community reports.")


def fmt_dt(value) -> str:
    try:
        return value.strftime("%d %b %Y, %H:%M UTC")
    except AttributeError:
        return str(value)
