"""Session handling for sign-in state, idle timeout and page guards.

Streamlit keeps state per browser tab (session_state). Signing in stores an Actor there; refreshing the tab signs you out.
This is a deliberate, simple design. For production, front the app with OIDC (st.login) or a reverse proxy.
"""
from __future__ import annotations

import time

import streamlit as st

from config import settings
from services import auth
from services.rbac import GUEST, Actor, can
from ui.components.layout import link


def current_actor() -> Actor:
    actor = st.session_state.get("actor", GUEST)
    if not actor.is_guest:
        last = st.session_state.get("last_seen", time.time())
        if time.time() - last > settings.SESSION_IDLE_MINUTES * 60:
            auth.log_logout(actor, "session_expired")
            st.session_state.pop("actor", None)
            st.session_state["notice"] = "You were signed out after a period of inactivity."
            return GUEST
        st.session_state["last_seen"] = time.time()
    return actor


def sign_in(actor: Actor) -> None:
    st.session_state["actor"] = actor
    st.session_state["last_seen"] = time.time()
    st.session_state.pop("anon_token", None)       # guest identity is dropped when an account takes over


def sign_out() -> None:
    actor = st.session_state.get("actor", GUEST)
    auth.log_logout(actor)
    for k in ("actor", "last_seen", "last_run"):
        st.session_state.pop(k, None)


def guard(permission: str, message: str | None = None) -> Actor:
    """Stop the page with a clear message unless the current actor holds `permission` (defence in depth: nav also hides pages)."""
    actor = current_actor()
    if not can(actor, permission):
        who = settings.ROLE_LABELS.get(actor.role, actor.role)
        st.error(message or f"This page is not available to your account type ({who}).")
        if actor.is_guest:
            link("ui/pages/10_Account.py", "Sign in")
        st.stop()
    return actor
