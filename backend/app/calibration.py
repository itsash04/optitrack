from __future__ import annotations

from datetime import datetime, timedelta, timezone


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def calibration_status(due_at: datetime | None, now: datetime | None = None, latest_result: str | None = None) -> str:
    """Return a clear registry status using a 30-day upcoming-due window."""
    if latest_result == "failed":
        return "calibration_failed"
    due = as_utc(due_at)
    if due is None:
        return "uncalibrated"
    current = as_utc(now or datetime.now(timezone.utc))
    assert current is not None
    if due < current:
        return "overdue"
    if due <= current + timedelta(days=30):
        return "due_soon"
    return "current"
