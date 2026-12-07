import pytest

from config import settings
from db.connection import transaction
from services import admin_service, auth, privacy, report_service
from services.report_service import ReportError
from tests.conftest import make_png

LAT, LON = settings.MAP_CENTER


def _submit(token="tok-1", **kw):
    args = dict(token=token, category="garbage_accumulation", severity=3, description="pile", latitude=LAT, longitude=LON)
    args.update(kw)
    return report_service.submit_report(**args)


def test_submit_and_privacy(tmp_db):
    pid = _submit(description="call 9876543210", photo_bytes=make_png())
    assert pid.startswith("CS-")
    d = report_service.report_detail(pid)
    assert "reporter_hash" not in d["report"]
    assert "9876543210" not in d["report"]["description"]
    assert len(d["photos"]) == 1 and d["authority"] == []


def test_validation(tmp_db):
    with pytest.raises(ReportError):
        _submit(latitude=0.0, longitude=0.0)          # outside pilot area
    with pytest.raises(ReportError):
        _submit(severity=7)
    with pytest.raises(ReportError):
        _submit(category="bogus")
    with pytest.raises(ReportError):
        _submit(photo_bytes=b"junk")


def test_duplicate_by_same_reporter_blocked_but_other_reporter_allowed(tmp_db):
    _submit(token="a")
    with pytest.raises(ReportError):
        _submit(token="a")
    _submit(token="b")  # an independent report of the same spot is valuable evidence


def test_reused_photo_rejected(tmp_db):
    img = make_png()
    _submit(token="a", photo_bytes=img)
    with pytest.raises(ReportError):
        _submit(token="b", latitude=LAT + 0.01, photo_bytes=img)


def test_rate_limit(tmp_db, monkeypatch):
    monkeypatch.setattr(settings, "MAX_REPORTS_PER_DAY_PER_TOKEN", 2)
    _submit(latitude=LAT + 0.001)
    _submit(latitude=LAT + 0.002)
    with pytest.raises(ReportError):
        _submit(latitude=LAT + 0.003)


def test_voting_rules_and_community_resolution(tmp_db):
    pid = _submit(token="owner")
    with pytest.raises(ReportError):
        report_service.cast_vote("owner", pid, "still_there")   # own report
    for i in range(settings.COMMUNITY_RESOLVE_VOTES):
        report_service.cast_vote(f"v{i}", pid, "looks_cleaned")
    d = report_service.report_detail(pid)
    assert d["report"]["status"] == "resolved" and d["report"]["resolution_source"] == "community"
    assert d["authority"] == []   # community resolution never implies authority action
    with pytest.raises(ReportError):
        report_service.cast_vote("late", pid, "still_there")     # no votes on closed reports


def test_vote_is_changeable_not_duplicated(tmp_db):
    pid = _submit(token="owner")
    report_service.cast_vote("v", pid, "still_there")
    report_service.cast_vote("v", pid, "also_seen")
    assert report_service.report_detail(pid)["votes"] == {"also_seen": 1}


def test_authority_response_needs_reference_and_admin(tmp_db):
    pid = _submit()
    aid = auth.create_admin("moderator", "a-long-password")
    with pytest.raises(ReportError):
        admin_service.log_authority_response(pid, "acknowledged", " ", aid)
    admin_service.log_authority_response(pid, "acknowledged", "Ticket #4821", aid)
    a = report_service.report_detail(pid)["authority"]
    assert len(a) == 1 and a[0]["reference"] == "Ticket #4821"


def test_admin_status_workflow_enforced(tmp_db):
    pid = _submit()
    aid = auth.create_admin("moderator", "a-long-password")
    admin_service.set_status(pid, "rejected", aid)
    with pytest.raises(ReportError):
        admin_service.set_status(pid, "resolved", aid)
    assert report_service.report_detail(pid) is None  # rejected reports are hidden publicly


def test_auth(tmp_db):
    auth.create_admin("moderator", "a-long-password")
    assert auth.authenticate("moderator", "a-long-password")
    assert auth.authenticate("moderator", "wrong") is None
    assert auth.authenticate("nobody", "a-long-password") is None
    with pytest.raises(ValueError):
        auth.create_admin("ab", "a-long-password")
    with pytest.raises(ValueError):
        auth.create_admin("moderator2", "short")
