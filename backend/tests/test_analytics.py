from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.analytics import calculate_drift, calculate_imr_chart, calculate_process_capability


def make_rows(values, station="OPT-TEST"):
    start = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    return [
        SimpleNamespace(
            id=index + 1,
            measured_at=start + timedelta(minutes=index),
            station_id=station,
            sample_id=f"S-{index + 1:03d}",
            measured_value=float(value),
            spec_lower=47.0,
            spec_upper=53.0,
        )
        for index, value in enumerate(values)
    ]


def test_imr_chart_returns_limits_and_points():
    rows = make_rows([49.9, 50.1, 50.0, 50.2, 49.8])
    result = calculate_imr_chart(rows)
    assert result["chart_type"] == "individuals_moving_range"
    assert result["measurement_count"] == 5
    assert result["individuals"]["ucl"] > result["individuals"]["center_line"]
    assert result["individuals"]["lcl"] < result["individuals"]["center_line"]
    assert len(result["points"]) == 5


def test_process_capability_calculates_indices():
    rows = make_rows([49.9, 50.1, 50.0, 50.2, 49.8, 50.05])
    result = calculate_process_capability(rows)
    assert result["measurement_count"] == 6
    assert result["cp"] > 0
    assert result["cpk"] > 0
    assert result["out_of_spec_count"] == 0


def test_capability_rejects_inconsistent_spec_limits():
    rows = make_rows([49.9, 50.1, 50.0])
    rows[-1].spec_upper = 52.0
    with pytest.raises(ValueError, match="inconsistent specification limits"):
        calculate_process_capability(rows)


def test_drift_flags_clear_increasing_trend():
    # 0.03 units per minute = 1.8 units per hour, plus a small deterministic pattern.
    values = [49.0 + (0.03 * index) + ((index % 4) - 1.5) * 0.02 for index in range(60)]
    result = calculate_drift(make_rows(values))
    assert result["direction"] == "increasing"
    assert result["drift_detected"] is True
    assert result["slope_per_hour"] > 0.25


def test_drift_does_not_flag_flat_series():
    values = [50.0 + ((index % 3) - 1) * 0.02 for index in range(60)]
    result = calculate_drift(make_rows(values))
    assert result["drift_detected"] is False


def test_imr_requires_at_least_two_rows():
    with pytest.raises(ValueError, match="At least two measurements"):
        calculate_imr_chart(make_rows([50.0]))
