import pytest

from config import settings
from db.connection import transaction
from db.repositories import users as users_repo
from services import auth, user_service
from services.rbac import Actor, PermissionDenied


def _admin():
    uid, _ = auth.create_user("root_admin", "a-very-long-admin-pw", "admin")
    return Actor(uid, "root_admin", "admin")


def test_register_login_and_password_hashing(tmp_db):
    actor, code = auth.register_citizen("maya_k", "sunshine-42", "Maya")
    assert actor.role == "citizen" and len(code) == 14
    with transaction() as conn:
        assert "sunshine-42" not in users_repo.get_by_username(conn, "maya_k")["password_hash"]
    assert auth.authenticate("maya_k", "sunshine-42").username == "maya_k"
    assert auth.authenticate("MAYA_K", "sunshine-42").user_id == actor.user_id     # case-insensitive username


def test_failed_login_is_generic_and_locks_account(tmp_db):
    auth.register_citizen("lock_me", "correct-horse-1")
    for _ in range(settings.MAX_FAILED_LOGINS - 1):
        with pytest.raises(auth.AuthError) as e:
            auth.authenticate("lock_me", "wrong")
        assert "Invalid username or password" in str(e.value)
    with pytest.raises(auth.AccountLocked):
        auth.authenticate("lock_me", "wrong")
    with pytest.raises(auth.AccountLocked):
        auth.authenticate("lock_me", "correct-horse-1")          # even the right password is refused while locked
    with pytest.raises(auth.AuthError) as e:
        auth.authenticate("no_such_user", "whatever")
    assert "Invalid username or password" in str(e.value)       # same message for unknown users


def test_password_and_username_policy(tmp_db):
    with pytest.raises(auth.WeakPassword):
        auth.register_citizen("shorty", "abc")
    with pytest.raises(auth.WeakPassword):
        auth.register_citizen("pwuser", "password1")
    with pytest.raises(ValueError):
        auth.register_citizen("admin", "long-enough-pw")         # reserved
    with pytest.raises(ValueError):
        auth.register_citizen("bad name!", "long-enough-pw")
    auth.register_citizen("dupe_user", "long-enough-pw")
    with pytest.raises(ValueError):
        auth.register_citizen("DUPE_USER", "long-enough-pw")


def test_staff_password_minimum_is_stricter(tmp_db):
    with pytest.raises(auth.WeakPassword):
        auth.create_user("officer1", "nine-char", "authority", organisation="Ward 1")
    auth.create_user("officer1", "ten-or-more-chars", "authority", organisation="Ward 1")


def test_change_password_requires_old_password(tmp_db):
    actor, _ = auth.register_citizen("changer", "first-password-1")
    with pytest.raises(auth.AuthError):
        auth.change_password(actor, "wrong-old", "second-password-2")
    auth.change_password(actor, "first-password-1", "second-password-2")
    assert auth.authenticate("changer", "second-password-2")
    with pytest.raises(auth.AuthError):
        auth.authenticate("changer", "first-password-1")


def test_recovery_code_resets_password_once_and_rotates(tmp_db):
    _, code = auth.register_citizen("forgetful", "original-pass-1")
    with pytest.raises(auth.AuthError):
        auth.reset_with_recovery("forgetful", "AAAA-BBBB-CCCC", "brand-new-pass-1")
    new_code = auth.reset_with_recovery("forgetful", code.lower(), "brand-new-pass-1")
    assert auth.authenticate("forgetful", "brand-new-pass-1") and new_code != code
    with pytest.raises(auth.AuthError):
        auth.reset_with_recovery("forgetful", code, "another-pass-123")   # old code no longer works


def test_staff_cannot_use_recovery_flow(tmp_db):
    auth.create_user("an1", "analyst-password-1", "analyst")
    with pytest.raises(auth.AuthError):
        auth.reset_with_recovery("an1", "AAAA-BBBB-CCCC", "whatever-pass-123")


def test_admin_creates_staff_with_temp_password_forced_change(tmp_db):
    admin = _admin()
    pw = user_service.create_staff(admin, "officer_w5", "authority", "Officer", "Ward 5 Sanitation")
    actor = auth.authenticate("officer_w5", pw)
    assert actor.must_change_password and actor.organisation == "Ward 5 Sanitation"
    auth.change_password(actor, pw, "my-own-new-password")
    assert not auth.authenticate("officer_w5", "my-own-new-password").must_change_password
    with pytest.raises(ValueError):
        user_service.create_staff(admin, "officer2", "authority", "No Org", "")     # authority needs an organisation


def test_only_admin_manages_users_and_cannot_lock_out_last_admin(tmp_db):
    admin = _admin()
    uid, _ = auth.create_user("analyst_a", "analyst-password-1", "analyst")
    analyst = Actor(uid, "analyst_a", "analyst")
    with pytest.raises(PermissionDenied):
        user_service.create_staff(analyst, "x_user", "analyst")
    with pytest.raises(PermissionDenied):
        user_service.list_users(analyst)
    with pytest.raises(ValueError):
        user_service.set_active(admin, admin.user_id, False)          # cannot deactivate self / last admin
    user_service.set_active(admin, uid, False)
    with pytest.raises(auth.AuthError):
        auth.authenticate("analyst_a", "analyst-password-1")          # deactivated accounts cannot sign in


def test_audit_log_records_security_events(tmp_db):
    admin = _admin()
    auth.register_citizen("audited", "audited-password-1")
    with pytest.raises(auth.AuthError):
        auth.authenticate("audited", "bad")
    auth.authenticate("audited", "audited-password-1")
    actions = {r["action"] for r in user_service.audit_log(admin)}
    assert {"account_created", "login_failed", "login"} <= actions
    with pytest.raises(PermissionDenied):
        user_service.audit_log(Actor(None, "guest", "guest"))
