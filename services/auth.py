"""Authentication: proving who a person is (username + password), with lockout, recovery code and audit trail."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from config import settings
from db.connection import transaction
from db.repositories import users as users_repo
from services.rbac import Actor

ITERATIONS = 200_000
_DUMMY = None
_COMMON = {"password", "password1", "12345678", "123456789", "1234567890", "qwerty123", "letmein123", "iloveyou",
           "admin12345", "welcome123", "cleanspot", "cleanspot123"}
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


class AuthError(Exception):
    """Generic sign-in failure (never says whether the username exists)."""


class AccountLocked(AuthError):
    pass


class WeakPassword(ValueError):
    pass


# ------------------------------------------------------------------ passwords
def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, expected = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(dk.hex(), expected)
    except (ValueError, TypeError):
        return False


def validate_username(username: str) -> str:
    username = (username or "").strip()
    if not re.match(settings.USERNAME_PATTERN, username):
        raise ValueError("Username must be 3-30 characters: letters, numbers, dot, dash or underscore.")
    if username.lower() in settings.RESERVED_USERNAMES:
        raise ValueError("That username is reserved. Please choose another.")
    return username


def validate_password(role: str, username: str, password: str) -> None:
    need = settings.MIN_PASSWORD_LEN.get(role, 10)
    if len(password or "") < need:
        raise WeakPassword(f"Password must be at least {need} characters for this account type.")
    if password.lower() in _COMMON or password.lower() == (username or "").lower():
        raise WeakPassword("That password is too easy to guess. Please choose a different one.")


# ------------------------------------------------------------------- recovery
def _new_recovery_code() -> str:
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(12))
    return "-".join(raw[i:i + 4] for i in range(0, 12, 4))


def _norm_code(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (code or "").upper())


# ------------------------------------------------------------------- helpers
def _actor(row) -> Actor:
    return Actor(user_id=row["id"], username=row["username"], role=row["role"], organisation=row["organisation"],
                 display_name=row["display_name"], must_change_password=bool(row["must_change_password"]))


def _audit(conn, actor_id, name, role, action, target=None, detail=None):
    users_repo.audit(conn, actor_id=actor_id, actor_name=name, actor_role=role, action=action, target=target, detail=detail)


def create_user(username: str, password: str, role: str, *, display_name: str | None = None,
                organisation: str | None = None, must_change_password: bool = False, created_by: int | None = None,
                with_recovery: bool = False) -> tuple[int, str | None]:
    """Low-level creation used by scripts, registration and admin tooling. Returns (user_id, recovery_code_or_None)."""
    if role not in settings.ROLES:
        raise ValueError("Unknown role.")
    username = validate_username(username) if role == "citizen" else (username or "").strip()
    if role != "citizen" and not re.match(settings.USERNAME_PATTERN, username):
        raise ValueError("Username must be 3-30 characters: letters, numbers, dot, dash or underscore.")
    validate_password(role, username, password)
    code = _new_recovery_code() if with_recovery else None
    with transaction() as conn:
        if users_repo.get_by_username(conn, username):
            raise ValueError("That username is already taken.")
        uid = users_repo.create_user(
            conn, username=username, password_hash=hash_password(password), role=role,
            display_name=(display_name or "").strip() or None, organisation=(organisation or "").strip() or None,
            must_change_password=must_change_password,
            recovery_hash=hash_password(_norm_code(code)) if code else None, created_by=created_by)
        if created_by:
            creator = users_repo.get_by_id(conn, created_by)
            _audit(conn, created_by, creator["username"] if creator else None, creator["role"] if creator else None,
                   "account_created", target=f"{role}:{username}")
        else:
            _audit(conn, uid, username, role, "account_created", target=f"{role}:{username}", detail="self-registered or CLI")
    return uid, code


def register_citizen(username: str, password: str, display_name: str | None = None) -> tuple[Actor, str]:
    """Self-service sign-up for citizens only. Returns the new actor and a ONE-TIME recovery code."""
    uid, code = create_user(username, password, "citizen", display_name=display_name, with_recovery=True)
    with transaction() as conn:
        return _actor(users_repo.get_by_id(conn, uid)), code


# ------------------------------------------------------------- sign in / out
def authenticate(username: str, password: str) -> Actor:
    """Return the Actor on success; raise AuthError / AccountLocked otherwise. Failures are counted per account.

    The error is raised AFTER the transaction commits, otherwise the failure counter and audit row would be rolled back.
    """
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password("dummy-password-for-timing")
    username = (username or "").strip()
    error: Exception | None = None
    actor: Actor | None = None
    with transaction() as conn:
        row = users_repo.get_by_username(conn, username)
        if row is None:
            verify_password(password or "", _DUMMY)                      # same cost whether or not the user exists
            _audit(conn, None, username[:60], None, "login_failed", detail="unknown user")
            error = AuthError("Invalid username or password.")
        elif users_repo.is_locked(conn, row["id"]):
            _audit(conn, row["id"], row["username"], row["role"], "login_blocked", detail="account locked")
            error = AccountLocked(f"Too many failed attempts. Try again in {settings.LOCKOUT_MINUTES} minutes.")
        elif not (verify_password(password or "", row["password_hash"]) and bool(row["is_active"])):
            locked = users_repo.record_login_failure(conn, row["id"], settings.MAX_FAILED_LOGINS, settings.LOCKOUT_MINUTES)
            _audit(conn, row["id"], row["username"], row["role"], "login_failed", detail="locked now" if locked else None)
            error = (AccountLocked(f"Too many failed attempts. Try again in {settings.LOCKOUT_MINUTES} minutes.")
                     if locked else AuthError("Invalid username or password."))
        else:
            users_repo.record_login_success(conn, row["id"])
            _audit(conn, row["id"], row["username"], row["role"], "login")
            actor = _actor(users_repo.get_by_id(conn, row["id"]))
    if error is not None:
        raise error
    return actor


def log_logout(actor: Actor, reason: str = "logout") -> None:
    if actor.user_id is None:
        return
    with transaction() as conn:
        _audit(conn, actor.user_id, actor.username, actor.role, reason)


def change_password(actor: Actor, old_password: str, new_password: str) -> None:
    with transaction() as conn:
        row = users_repo.get_by_id(conn, actor.user_id) if actor.user_id else None
        if row is None or not verify_password(old_password or "", row["password_hash"]):
            raise AuthError("Current password is incorrect.")
        validate_password(row["role"], row["username"], new_password)
        if verify_password(new_password, row["password_hash"]):
            raise WeakPassword("The new password must be different from the current one.")
        users_repo.set_password(conn, row["id"], hash_password(new_password), must_change=False)
        _audit(conn, row["id"], row["username"], row["role"], "password_changed")


def reset_with_recovery(username: str, code: str, new_password: str) -> str:
    """Citizen self-service reset using the one-time recovery code. Returns a NEW recovery code."""
    error: Exception | None = None
    new_code = ""
    with transaction() as conn:
        row = users_repo.get_by_username(conn, (username or "").strip())
        if row is None or row["role"] != "citizen" or not row["recovery_hash"] or not row["is_active"]:
            verify_password(code or "", _DUMMY or hash_password("x"))
            error = AuthError("Username or recovery code is not correct.")
        elif users_repo.is_locked(conn, row["id"]):
            error = AccountLocked(f"Too many failed attempts. Try again in {settings.LOCKOUT_MINUTES} minutes.")
        elif not verify_password(_norm_code(code), row["recovery_hash"]):
            users_repo.record_login_failure(conn, row["id"], settings.MAX_FAILED_LOGINS, settings.LOCKOUT_MINUTES)
            _audit(conn, row["id"], row["username"], row["role"], "recovery_failed")
            error = AuthError("Username or recovery code is not correct.")
        else:
            try:
                validate_password("citizen", row["username"], new_password)
            except WeakPassword as exc:
                error = exc
            else:
                new_code = _new_recovery_code()
                users_repo.set_password(conn, row["id"], hash_password(new_password), must_change=False)
                users_repo.set_recovery(conn, row["id"], hash_password(_norm_code(new_code)))
                _audit(conn, row["id"], row["username"], row["role"], "password_reset_with_recovery")
    if error is not None:
        raise error
    return new_code
