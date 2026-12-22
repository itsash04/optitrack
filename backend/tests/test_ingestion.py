from datetime import datetime, timezone

import pytest

from app.ingestion import normalize_measurement, parse_payload


def valid_row():
    return {
        "timestamp": "2026-06-01T10:00:00Z",
        "station_id": " station 01 ",
        "instrument_id": "inst-01",
        "operator_id": "op-07",
        "sample_id": "sample-001",
        "metric_name": "Optical Alignment",
        "measured_value": "50.25",
        "unit": "um",
        "spec_lower": "47",
        "spec_upper": "53",
        "batch_id": "batch-001",
    }


def test_normalizes_identifiers_and_metric_name():
    normalized = normalize_measurement(valid_row(), "demo.csv")
    assert normalized["station_id"] == "STATION-01"
    assert normalized["instrument_id"] == "INST-01"
    assert normalized["operator_id"] == "OP-07"
    assert normalized["metric_name"] == "optical_alignment"
    assert normalized["measured_value"] == 50.25
    assert normalized["measured_at"] == datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)


def test_rejects_missing_required_metadata():
    row = valid_row()
    row["operator_id"] = " "
    with pytest.raises(ValueError, match="operator_id"):
        normalize_measurement(row, "demo.csv")


def test_rejects_invalid_specification_limits():
    row = valid_row()
    row["spec_lower"] = "53"
    row["spec_upper"] = "47"
    with pytest.raises(ValueError, match="spec_lower must be less"):
        normalize_measurement(row, "demo.csv")


def test_rejects_non_finite_measurements():
    row = valid_row()
    row["measured_value"] = "nan"
    with pytest.raises(ValueError, match="finite number"):
        normalize_measurement(row, "demo.csv")


def test_csv_parser_flags_unexpected_columns():
    content = (
        "timestamp,station_id,instrument_id,operator_id,sample_id,metric_name,"
        "measured_value,unit,spec_lower,spec_upper,unexpected_field\n"
        "2026-06-01T10:00:00Z,ST-01,IN-01,OP-01,SM-01,optical_alignment,50,um,47,53,x\n"
    ).encode()
    rows, warnings = parse_payload("measurements.csv", content)
    assert len(rows) == 1
    assert any("unexpected_field" in warning for warning in warnings)
