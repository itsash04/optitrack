from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.data_quality import build_alert_summary, build_data_quality_summary
from app.database import Base
from app.models import IngestionBatch, Measurement
from app.operations_models import AlertAcknowledgement, Instrument


def make_db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def measurement(**overrides):
    values = {
        "measured_at": datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc),
        "station_id": "OPT-01",
        "instrument_id": "INS-01",
        "operator_id": "OP-01",
        "sample_id": "SAMPLE-001",
        "metric_name": "optical_alignment",
        "measured_value": 50.0,
        "unit": "um",
        "spec_lower": 47.0,
        "spec_upper": 53.0,
        "batch_id": "1",
        "source_file": "demo.csv",
    }
    values.update(overrides)
    return Measurement(**values)


def test_quality_summary_detects_duplicates_schema_warnings_and_spec_violations():
    db = make_db()
    try:
        db.add_all([
            measurement(),
            measurement(),  # same station/instrument/sample/metric/timestamp identity
            measurement(sample_id="SAMPLE-002", measured_value=54.0),
        ])
        db.add(IngestionBatch(
            filename="incoming.csv", rows_received=5, rows_inserted=3, rows_skipped=2,
            warnings=[
                "Unexpected column(s) detected: extra_field. These may indicate schema drift.",
                "Required column(s) missing from file: operator_id.",
            ], errors=[{"row": 4, "error": "operator_id is missing"}],
        ))
        db.commit()

        result = build_data_quality_summary(db)
        assert result["measurement_count"] == 3
        assert result["duplicate_group_count"] == 1
        assert result["duplicate_excess_count"] == 1
        assert result["schema_drift_batch_count"] == 1
        assert result["missing_column_batch_count"] == 1
        assert result["rows_skipped_total"] == 2
        assert result["out_of_spec_count"] == 1
        assert result["overall_status"] == "critical"
    finally:
        db.close()


def test_alert_engine_creates_calibration_out_of_spec_and_ingestion_alerts():
    db = make_db()
    try:
        db.add(measurement(measured_value=54.0))
        db.add(IngestionBatch(
            filename="schema-drift.csv", rows_received=1, rows_inserted=0, rows_skipped=1,
            warnings=["Unexpected column(s) detected: extra_field."],
            errors=[{"row": 2, "error": "measured_value is missing"}],
        ))
        db.add(Instrument(
            instrument_id="INS-UNCAL", station_id="OPT-UNCAL",
            calibration_interval_days=180, active=True,
        ))
        db.commit()

        summary = build_alert_summary(db)
        keys = {item["alert_key"] for item in summary["alerts"]}
        assert "schema-drift:batch:1" in keys
        assert "invalid-rows:batch:1" in keys
        assert "out-of-spec:OPT-01:optical_alignment" in keys
        assert "calibration:INS-UNCAL:uncalibrated" in keys
        assert summary["critical_count"] >= 1
        assert summary["warning_count"] >= 1
    finally:
        db.close()


def test_alert_acknowledgement_is_reflected_in_alert_summary():
    db = make_db()
    try:
        db.add(Instrument(
            instrument_id="INS-UNCAL", station_id="OPT-UNCAL",
            calibration_interval_days=180, active=True,
        ))
        db.commit()
        db.add(AlertAcknowledgement(
            alert_key="calibration:INS-UNCAL:uncalibrated",
            acknowledged_by="TEST-OPERATOR",
            note="Investigating simulated record.",
        ))
        db.commit()

        summary = build_alert_summary(db)
        alert = next(item for item in summary["alerts"] if item["alert_key"] == "calibration:INS-UNCAL:uncalibrated")
        assert alert["acknowledged"] is True
        assert alert["acknowledged_by"] == "TEST-OPERATOR"
        assert summary["acknowledged_count"] == 1
        assert summary["open_count"] == 0
    finally:
        db.close()


def test_quality_summary_flags_blank_metadata_invalid_specs_and_non_finite_values():
    db = make_db()
    try:
        db.add(measurement(
            station_id=" ", sample_id="SAMPLE-BAD", measured_value=float("inf"),
            spec_lower=55.0, spec_upper=45.0,
        ))
        db.commit()
        result = build_data_quality_summary(db)
        assert result["missing_metadata_count"] == 1
        assert result["invalid_spec_count"] == 1
        assert result["non_finite_measurement_count"] == 1
        assert result["overall_status"] == "critical"
        check_status = {item["check_id"]: item["status"] for item in result["checks"]}
        assert check_status["required_metadata"] == "critical"
        assert check_status["numeric_validity"] == "critical"
    finally:
        db.close()
