from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.gauge_rr import calculate_crossed_gauge_rr


def make_crossed_rows(parts=10, operators=3, trials=2):
    start = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    rows = []
    for part_index in range(parts):
        part = f"PART-{part_index + 1:02d}"
        baseline = 49.2 + part_index * 0.12
        for operator_index in range(operators):
            operator = f"OP-{operator_index + 1:02d}"
            bias = (operator_index - 1) * 0.025
            for trial in range(1, trials + 1):
                repeat_error = ((part_index + operator_index + trial) % 5 - 2) * 0.012
                rows.append(SimpleNamespace(
                    station_id="GRR-01",
                    instrument_id="INS-GRR-01",
                    metric_name="optical_alignment",
                    unit="um",
                    spec_lower=47.0,
                    spec_upper=53.0,
                    part_id=part,
                    operator_id=operator,
                    trial=trial,
                    measured_value=baseline + bias + repeat_error,
                    measured_at=start + timedelta(minutes=len(rows)),
                ))
    return rows


def test_crossed_gauge_rr_returns_expected_design_and_metrics():
    result = calculate_crossed_gauge_rr(make_crossed_rows())
    assert result["study_design"] == "crossed_two_way_random_effects_anova"
    assert result["measurement_count"] == 60
    assert result["part_count"] == 10
    assert result["operator_count"] == 3
    assert result["trials_per_part_operator"] == 2
    assert result["key_results"]["total_gauge_rr_percent_contribution"] >= 0
    assert result["key_results"]["number_of_distinct_categories"] is not None
    assert len(result["operator_means"]) == 3
    assert len(result["part_means"]) == 10


def test_crossed_gauge_rr_rejects_unbalanced_design():
    rows = make_crossed_rows()
    rows.pop()
    with pytest.raises(ValueError, match="not balanced"):
        calculate_crossed_gauge_rr(rows)


def test_crossed_gauge_rr_rejects_single_trial_design():
    with pytest.raises(ValueError, match="At least two repeated trials"):
        calculate_crossed_gauge_rr(make_crossed_rows(trials=1))


def test_crossed_gauge_rr_rejects_multiple_instruments():
    rows = make_crossed_rows()
    rows[-1].instrument_id = "INS-OTHER"
    with pytest.raises(ValueError, match="one station, instrument"):
        calculate_crossed_gauge_rr(rows)


def test_crossed_gauge_rr_rejects_duplicate_trial():
    rows = make_crossed_rows()
    duplicate = SimpleNamespace(**vars(rows[0]))
    rows.append(duplicate)
    with pytest.raises(ValueError, match="Duplicate trial"):
        calculate_crossed_gauge_rr(rows)
