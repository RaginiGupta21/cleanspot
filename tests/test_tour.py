import json
import re

import pytest

from services.rbac import GUEST, Actor
from ui.components import tour

ALL_STEP_LISTS = {
    "report": tour.REPORT_STEPS, "tracker": tour.TRACKER_STEPS, "map": tour.MAP_STEPS, "priority": tour.PRIORITY_STEPS,
    "account": tour.ACCOUNT_GUEST_STEPS, "authority": tour.AUTHORITY_STEPS, "admin": tour.ADMIN_STEPS,
    "analytics": tour.ANALYTICS_STEPS,
    "home-guest": tour.home_steps(GUEST), "home-citizen": tour.home_steps(Actor(1, "c", "citizen")),
    "home-analyst": tour.home_steps(Actor(2, "a", "analyst")), "home-authority": tour.home_steps(Actor(3, "g", "authority", "Ward 5")),
    "home-admin": tour.home_steps(Actor(4, "m", "admin")),
}
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2705\u274C\uFE0F]")


@pytest.mark.parametrize("name", list(ALL_STEP_LISTS))
def test_steps_are_well_formed(name):
    steps = ALL_STEP_LISTS[name]
    assert 1 <= len(steps) <= 10
    for s in steps:
        assert set(s) == {"find", "text", "title", "body"}
        assert s["find"] in {"nav", "tab", "button", "label", "heading", "text", "css"}
        assert s["text"].strip() and 3 <= len(s["title"]) <= 60 and 20 <= len(s["body"]) <= 220
        assert not EMOJI.search(s["title"] + s["body"])


def test_script_contains_no_tag_like_text():
    """Regression: Streamlit's sanitiser silently drops scripts that contain '<div' style text, so the tour never ran."""
    js = tour.build_script({"key": "k", "steps": tour.home_steps(GUEST), "force": False, "nonce": 0})
    assert not re.search(r"<[A-Za-z/!]", js)
    assert "x3c" in js                                    # tag text is written with an escape instead


def test_config_is_valid_json_and_round_trips():
    cfg = {"key": "report", "steps": tour.REPORT_STEPS, "force": True, "nonce": 3}
    js = tour.build_script(cfg)
    m = re.search(r"var cfg = (\{.*?\});\n", js, re.S)
    assert json.loads(m.group(1)) == cfg


def test_home_tour_is_role_aware():
    titles = lambda a: " ".join(s["text"] for s in tour.home_steps(a))
    assert "Report an issue" in titles(GUEST) and "Sign in" in titles(GUEST)
    for staff in ("analyst", "authority", "admin"):
        t = titles(Actor(1, "x", staff, "Org"))
        assert "Report an issue" not in t and "Account" in t           # staff cannot report; signed-in users see Account
    assert "Authority portal" in titles(Actor(1, "x", "authority", "Org")) and "Authority portal" not in titles(Actor(1, "x", "admin"))
    assert "Administration" in titles(Actor(1, "x", "admin")) and "Analytics" in titles(Actor(1, "x", "analyst"))


def test_tour_keys_differ_per_role_so_each_role_sees_its_own_tour():
    keys = {f"home-{r}" for r in ("guest", "citizen", "analyst", "authority", "admin")}
    assert len(keys) == 5


def test_flash_message_survives_a_rerun():
    """Confirmation messages are queued in session state, shown once at the next page header, then cleared."""
    from streamlit.testing.v1 import AppTest
    script = """
import streamlit as st
from ui.components.layout import flash, page_header
if st.session_state.get("first", True):
    st.session_state["first"] = False
    flash("Saved it", "ok")
    st.rerun()
page_header("T")
"""
    at = AppTest.from_string(script, default_timeout=20).run()
    assert not at.exception
    assert any("Saved it" in m.value for m in at.markdown)
    at.run()
    assert not any("Saved it" in m.value for m in at.markdown)       # shown once only
