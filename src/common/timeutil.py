"""India time helpers shared by Person A's Lambdas.

The demo parent lives in Asia/Kolkata. Storing timestamps in UTC and deciding
the "day" in IST avoids the classic bug where an early-morning IST check-in
lands on yesterday's date in UTC.
"""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def ensure_utc(value: datetime | None = None) -> datetime:
    value = value or datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def iso_utc(value: datetime | None = None) -> str:
    return ensure_utc(value).isoformat(timespec="seconds")


def now_ist(value: datetime | None = None) -> datetime:
    return ensure_utc(value).astimezone(IST)


def today_ist(value: datetime | None = None) -> str:
    return now_ist(value).strftime("%Y-%m-%d")


def date_from_timestamp(timestamp: int | float | None) -> str:
    """Telegram's ``message.date`` (unix seconds) -> IST calendar date."""
    if timestamp is None:
        return today_ist()
    try:
        return datetime.fromtimestamp(float(timestamp), tz=IST).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return today_ist()


def parse_iso(value: object) -> datetime | None:
    """Parse an ISO timestamp (with Z, offset or naive-UTC) into aware UTC."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        # Python 3.12 handles +0530; older/odd formats fall back to None.
        return None
    return ensure_utc(parsed)
