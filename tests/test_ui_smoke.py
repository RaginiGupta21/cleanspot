"""Every page must load without an exception, with and without data."""
import glob
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analytics.synthetic import generate  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted(glob.glob(str(ROOT / "ui" / "pages" / "*.py")))


@pytest.mark.parametrize("page", PAGES)
def test_page_loads_empty(tmp_db, page):
    at = AppTest.from_file(page, default_timeout=60).run()
    assert not at.exception, at.exception


@pytest.mark.parametrize("page", PAGES)
def test_page_loads_with_demo_data(tmp_db, page, monkeypatch):
    import sys
    from scripts.seed_demo_data import main as seed
    monkeypatch.setattr(sys, "argv", ["seed"])
    seed()
    at = AppTest.from_file(page, default_timeout=90)
    at.session_state["include_synthetic"] = True
    at.run()
    assert not at.exception, at.exception


def test_main_app_runs(tmp_db):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception, at.exception
