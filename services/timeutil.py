"""All timestamps are stored as naive UTC strings 'YYYY-MM-DD HH:MM:SS'."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

FMT = "%Y-%m-%d %H:%M:%S"


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_db(dt: datetime) -> str:
    return dt.strftime(FMT)


def hours_ago(h: float) -> str:
    return to_db(utcnow() - timedelta(hours=h))
