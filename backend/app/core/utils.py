"""Small shared helpers: UTC timestamps and JSON-safe coercion."""
from __future__ import annotations

from datetime import datetime, timezone


def now() -> str:
    """ISO-8601 UTC with a trailing Z, matching the frontend's expectations."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def iso_in(seconds: int) -> str:
    from datetime import timedelta

    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def month_label(value: str | None) -> str | None:
    dt = parse_dt(value)
    return dt.strftime("%b") if dt else None
