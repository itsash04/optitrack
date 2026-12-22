from datetime import datetime, timedelta, timezone

from app.calibration import calibration_status


def test_calibration_status_rules():
    now = datetime(2026, 12, 22, tzinfo=timezone.utc)
    assert calibration_status(None, now) == "uncalibrated"
    assert calibration_status(now - timedelta(days=1), now) == "overdue"
    assert calibration_status(now + timedelta(days=12), now) == "due_soon"
    assert calibration_status(now + timedelta(days=60), now) == "current"
    assert calibration_status(now + timedelta(days=60), now, latest_result="failed") == "calibration_failed"
