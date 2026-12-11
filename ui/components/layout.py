"""Reusable layout blocks. All dynamic text is HTML-escaped."""
from __future__ import annotations

import html

import streamlit as st


def flash(text: str, kind: str = "ok") -> None:
    """Queue a confirmation message that survives the st.rerun() that usually follows an action."""
    st.session_state["_flash"] = (kind, text)


def _show_flash() -> None:
    item = st.session_state.pop("_flash", None)
    if item:
        callout(item[1], item[0])


def page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    eb = f'<div class="eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    sub = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(f'<div class="cs-hero">{eb}<h1>{html.escape(title)}</h1>{sub}</div>', unsafe_allow_html=True)
    _show_flash()


def callout(text: str, kind: str = "info", escape: bool = True) -> None:
    """kind: info | warn | danger | ok | neutral. Pass escape=False only for trusted markup (e.g. <b>)."""
    body = html.escape(text) if escape else text
    cls = "" if kind == "info" else f" {kind}"
    st.markdown(f'<div class="cs-callout{cls}">{body}</div>', unsafe_allow_html=True)


def cards(items: list[tuple[str, str]], numbered: bool = False) -> None:
    """Grid of simple cards: [(title, text), ...]."""
    out = []
    for i, (t, d) in enumerate(items, 1):
        step = f'<div class="cs-step">{i}</div>' if numbered else ""
        out.append(f'<div class="cs-card">{step}<h4>{html.escape(t)}</h4><p>{html.escape(d)}</p></div>')
    st.markdown(f'<div class="cs-grid">{"".join(out)}</div>', unsafe_allow_html=True)


def section(title: str, caption: str = "") -> None:
    st.markdown(f"### {title}")
    if caption:
        st.caption(caption)


def footer() -> None:
    st.markdown('<div class="cs-footer">CleanSpot is a community evidence tool. Priority scores show where reports suggest attention '
                'is needed; they do not mean any authority has been notified or has acted.</div>', unsafe_allow_html=True)


def link(path: str, label: str, container=None) -> None:
    """Navigation link that degrades to plain text if the target page is not registered (e.g. in isolated tests)."""
    target = container or st
    try:
        target.page_link(path, label=label)
    except Exception:  # noqa: BLE001 - StreamlitPageNotFoundError when the page is not in the active navigation
        target.markdown(f"**{label}**")
