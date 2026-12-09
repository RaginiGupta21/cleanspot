import pytest

from services import rbac
from services.rbac import GUEST, Actor, PermissionDenied, can, require


def A(role):
    return Actor(user_id=1, username=role, role=role)


def test_guest_and_citizen_can_report_and_vote_staff_cannot():
    for r in (GUEST, A("citizen")):
        assert can(r, "report.create") and can(r, "feedback.vote")
    for r in ("analyst", "authority", "admin"):
        assert not can(A(r), "report.create") and not can(A(r), "feedback.vote")


def test_only_authority_can_acknowledge_or_act_admin_can_forward():
    assert can(A("authority"), "authority.respond") and not can(A("admin"), "authority.respond")
    assert can(A("admin"), "authority.forward") and can(A("authority"), "authority.forward")
    for r in ("guest", "citizen", "analyst"):
        assert not can(Actor(None, r, r), "authority.forward")


def test_moderation_and_user_management_are_admin_only():
    for perm in ("report.moderate", "user.manage", "audit.view"):
        assert [r for r in ("guest", "citizen", "analyst", "authority", "admin") if can(Actor(None, r, r), perm)] == ["admin"]


def test_analytics_access():
    assert can(A("analyst"), "analytics.run") and can(A("admin"), "analytics.run")
    assert can(A("authority"), "analytics.view") and not can(A("authority"), "analytics.run")
    assert not can(GUEST, "analytics.view") and not can(A("citizen"), "analytics.view")


def test_require_raises_and_unknown_permission_denied():
    with pytest.raises(PermissionDenied):
        require(GUEST, "user.manage")
    assert not can(A("admin"), "does.not.exist")


def test_every_permission_has_a_label_and_matrix_covers_all_roles():
    assert set(rbac.PERMISSIONS) == set(rbac.PERMISSION_LABELS)
    row = rbac.permission_matrix()[0]
    assert {"guest", "citizen", "analyst", "authority", "admin"} <= set(row)
