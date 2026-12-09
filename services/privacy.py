"""Privacy helpers: anonymous tokens, coordinate rounding, PII redaction.

CleanSpot has no accounts. A random token lives in the browser session; only its salted
HMAC is stored, and only to enforce rate limits and one-vote-per-report.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets

from config import settings

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\s-]?){9,13}(?!\d)")


def _salt() -> bytes:
    p = settings.SALT_FILE
    if not p.exists():
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        p.write_bytes(secrets.token_bytes(32))
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    return p.read_bytes()


def new_token() -> str:
    return secrets.token_urlsafe(24)


def reporter_key(actor, guest_token: str) -> str:
    """Identity key for rate limits and one-vote-per-report: stable for signed-in accounts, per-session for guests."""
    return f"account:{actor.user_id}" if getattr(actor, "user_id", None) else guest_token


def hash_token(token: str) -> str:
    return hmac.new(_salt(), token.encode("utf-8"), hashlib.sha256).hexdigest()


def round_coord(value: float) -> float:
    return round(float(value), settings.PUBLIC_COORD_DECIMALS)


def redact_pii(text: str | None) -> str:
    """Mask emails and phone numbers that people sometimes type into descriptions."""
    if not text:
        return ""
    text = _EMAIL.sub("[email removed]", text)
    return _PHONE.sub("[number removed]", text)
