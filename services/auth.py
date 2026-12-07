"""Admin authentication using only the standard library (PBKDF2-HMAC-SHA256)."""
from __future__ import annotations

import hashlib
import hmac
import secrets

from db.connection import transaction
from db.repositories import admin as admin_repo

ITERATIONS = 200_000
_DUMMY = None


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt, expected = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iters))
        return hmac.compare_digest(dk.hex(), expected)
    except (ValueError, TypeError):
        return False


def create_admin(username: str, password: str) -> int:
    username = username.strip()
    if len(username) < 3:
        raise ValueError("Username must be at least 3 characters.")
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters.")
    with transaction() as conn:
        return admin_repo.create_admin(conn, username, hash_password(password))


def authenticate(username: str, password: str) -> int | None:
    """Return admin id on success. Runs a hash even for unknown users (timing safety)."""
    global _DUMMY
    if _DUMMY is None:
        _DUMMY = hash_password("dummy-password-for-timing")
    with transaction() as conn:
        row = admin_repo.get_admin(conn, username.strip())
    ok = verify_password(password, row["password_hash"] if row else _DUMMY)
    return row["id"] if (row and ok) else None
