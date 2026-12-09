"""Shared UI helpers: badges, session identity and disclaimers."""
from __future__ import annotations

import html

import streamlit as st

from config import settings
from services import privacy
from ui.components.auth_ui import current_actor

LEVEL_COLORS = {"Critical": "#b42318", "High": "#c2570c", "Medium": "#a16207", "Low": "#1a7f4b"}
SEVERITY_COLORS = {1: "#1a7f4b", 2: "#c9a227", 3: "#c2570c", 4: "#b42318"}
STATUS_COLORS = {"new": "#5f6b76", "verified": "#1d5fa8", "resolved": "#1a7f4b", "rejected": "#8a949e"}

NO_ACTION_NOTE = ("Priority shows where community evidence suggests attention is needed. "
                  "It does not mean any authority has been notified or has acted.")


def badge(text: str, color: str) -> str:
    return f'<span class="cs-badge" style="background:{color}">{html.escape(str(text))}</span>'


def level_badge(level: str) -> str:
    return badge(level, LEVEL_COLORS.get(level, "#666"))


def status_badge(status: str) -> str:
    return badge(settings.STATUS_LABELS.get(status, status), STATUS_COLORS.get(status, "#666"))


def get_token() -> str:
    """Anonymous per-session token for guests. Only its salted hash is ever stored."""
    if "anon_token" not in st.session_state:
        st.session_state["anon_token"] = privacy.new_token()
    return st.session_state["anon_token"]


def identity_key() -> str:
    """Stable key for signed-in accounts, per-session token for guests."""
    return privacy.reporter_key(current_actor(), get_token())


def include_synthetic() -> bool:
    return bool(st.session_state.get("include_synthetic", False))


def synthetic_banner() -> None:
    if include_synthetic():
        st.warning("Demo data is switched on: results include synthetic records, not real community reports.")


def fmt_dt(value) -> str:
    try:
        return value.strftime("%d %b %Y, %H:%M UTC")
    except AttributeError:
        return str(value)
