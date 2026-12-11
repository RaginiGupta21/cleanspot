"""Every page must load without an exception, with and without data."""
import glob
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analytics.synthetic import generate  # noqa: F401
from services.rbac import Actor

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted(glob.glob(str(ROOT / "ui" / "pages" / "*.py")))


def _role_for(page: str):
    """Sign in as the role that is allowed to see the page (guest for public pages)."""
    name = Path(page).name
    if name.startswith("6_"):
        return Actor(1, "an", "analyst")
    if name.startswith("7_"):
        return Actor(2, "gov", "authority", "Ward 5")
    if name.startswith("8_"):
        return Actor(3, "adm", "admin")
    return Actor(None, "guest", "guest")


@pytest.mark.parametrize("page", PAGES)
def test_page_loads_empty(tmp_db, page):
    at = AppTest.from_file(page, default_timeout=60)
    at.session_state["actor"] = _role_for(page)
    at.run()
    assert not at.exception, at.exception


@pytest.mark.parametrize("page", PAGES)
def test_page_loads_with_demo_data(tmp_db, page, monkeypatch):
    import sys
    from scripts.seed_demo_data import main as seed
    monkeypatch.setattr(sys, "argv", ["seed"])
    seed()
    at = AppTest.from_file(page, default_timeout=90)
    at.session_state["include_synthetic"] = True
    at.session_state["actor"] = _role_for(page)
    at.run()
    assert not at.exception, at.exception


def test_main_app_runs(tmp_db):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception, at.exception


def test_pages_with_a_useful_trained_model(tmp_db, monkeypatch):
    """Train on demo data, force the 'useful' flag, and make sure the risk column and ML tab render."""
    import sys
    from analytics import recurrence
    from analytics.pipeline import run_pipeline
    from scripts.seed_demo_data import main as seed
    monkeypatch.setattr(sys, "argv", ["seed"])
    seed()
    model, card = recurrence.train_from_db(include_synthetic=True, persist=False)
    recurrence.save(model, dict(card, useful=True))
    res = run_pipeline(include_synthetic=True)
    assert res["ranked"]["recurrence_risk"].notna().any()
    for page in ("5_Priority_Rankings.py", "6_Analytics.py"):
        at = AppTest.from_file(str(ROOT / "ui" / "pages" / page), default_timeout=120)
        at.session_state["include_synthetic"] = True
        at.session_state["actor"] = Actor(1, "an", "analyst")
        at.run()
        assert not at.exception, at.exception


@pytest.mark.parametrize("page,role", [("6_Analytics.py", "guest"), ("6_Analytics.py", "citizen"), ("7_Authority_Portal.py", "admin"),
                                       ("7_Authority_Portal.py", "analyst"), ("8_Administration.py", "authority"),
                                       ("8_Administration.py", "guest"), ("2_Report_Issue.py", "admin")])
def test_pages_block_unauthorised_roles(tmp_db, page, role):
    """Defence in depth: even if someone reaches a restricted page, it stops with a message and shows no data."""
    at = AppTest.from_file(str(ROOT / "ui" / "pages" / page), default_timeout=60)
    at.session_state["actor"] = Actor(None, "guest", "guest") if role == "guest" else Actor(9, role, role)
    at.run()
    assert not at.exception, at.exception
    assert at.error or at.warning or at.markdown          # a message is shown
    assert not at.tabs or page == "2_Report_Issue.py" and not at.tabs   # no restricted content (tabs) rendered


def test_tracker_search_finds_resolved_reports(tmp_db):
    """Searching by reference must find a report even if it is resolved (the default filter hides resolved reports)."""
    from config import settings
    from db.connection import transaction
    from db.repositories import reports as repo
    with transaction() as conn:
        rid = repo.insert_report(conn, public_id="CS-DONE22", category="other", description=None, severity=2,
                                 latitude=settings.MAP_CENTER[0], longitude=settings.MAP_CENTER[1], location_label="Old gate",
                                 reporter_hash="h", status="resolved", resolution_source="community")
        repo.add_status_history(conn, rid, None, "new", "system")
    at = AppTest.from_file(str(ROOT / "ui" / "pages" / "3_Issue_Tracker.py"), default_timeout=60)
    at.session_state["actor"] = Actor(None, "guest", "guest")
    at.run()
    assert not at.exception, at.exception
    assert len(at.dataframe[0].value) == 0                          # default filter: open reports only
    at.text_input[0].set_value("CS-DONE22").run()
    assert not at.exception, at.exception
    assert list(at.dataframe[0].value["ID"]) == ["CS-DONE22"]       # search ignores the status filter
