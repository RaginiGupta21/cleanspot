import pytest

from config import settings
from db.connection import transaction
from services import admin_service, auth, privacy, report_service
from services.rbac import PermissionDenied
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


def _actor(role, name=None, org=None):
    from services.rbac import Actor
    uid, _ = auth.create_user(name or f"{role}_user", "a-long-password-1", role, organisation=org)
    return Actor(user_id=uid, username=name or f"{role}_user", role=role, organisation=org)


def test_authority_response_needs_reference_and_authority_role(tmp_db):
    pid = _submit()
    officer = _actor("authority", org="Ward 5 Sanitation")
    with pytest.raises(ReportError):
        admin_service.log_authority_response(officer, pid, "acknowledged", " ")
    admin_service.log_authority_response(officer, pid, "acknowledged", "Ticket #4821")
    a = report_service.report_detail(pid)["authority"]
    assert len(a) == 1 and a[0]["reference"] == "Ticket #4821" and a[0]["actor_org"] == "Ward 5 Sanitation"


def test_admin_cannot_forge_authority_action_but_can_record_forwarding(tmp_db):
    pid = _submit()
    admin = _actor("admin")
    for kind in ("acknowledged", "action_reported", "cleared_confirmed"):
        with pytest.raises(PermissionDenied):
            admin_service.log_authority_response(admin, pid, kind, "REF-1")
    admin_service.log_authority_response(admin, pid, "forwarded", "email 3 Mar")
    assert report_service.report_detail(pid)["authority"][0]["response_type"] == "forwarded"


def test_admin_status_workflow_enforced_and_only_admin(tmp_db):
    pid = _submit()
    admin, analyst = _actor("admin"), _actor("analyst")
    with pytest.raises(PermissionDenied):
        admin_service.set_status(analyst, pid, "verified")
    admin_service.set_status(admin, pid, "rejected")
    with pytest.raises(ReportError):
        admin_service.set_status(admin, pid, "resolved")
    assert report_service.report_detail(pid) is None  # rejected reports are hidden publicly
