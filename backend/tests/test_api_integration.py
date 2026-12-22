from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def api_client():
    """Provide an isolated in-memory database for each HTTP workflow test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def build_trending_measurements_csv(count: int = 60) -> str:
    """Create deterministic, in-spec measurements with a detectable upward trend."""
    output = io.StringIO()
    columns = [
        "timestamp",
        "station_id",
        "instrument_id",
        "operator_id",
        "sample_id",
        "metric_name",
        "measured_value",
        "unit",
        "spec_lower",
        "spec_upper",
        "batch_id",
    ]
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    start = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)

    for index in range(count):
        measured_at = start + timedelta(minutes=index)
        small_pattern = ((index % 4) - 1.5) * 0.002
        value = 49.0 + (0.03 * index) + small_pattern
        writer.writerow(
            {
                "timestamp": measured_at.isoformat().replace("+00:00", "Z"),
                "station_id": "OPT-INT-01",
                "instrument_id": "INS-INT-01",
                "operator_id": "OP-INT-01",
                "sample_id": f"INT-SAMPLE-{index + 1:03d}",
                "metric_name": "optical_alignment",
                "measured_value": f"{value:.5f}",
                "unit": "um",
                "spec_lower": "47",
                "spec_upper": "53",
                "batch_id": "INT-BATCH-01",
            }
        )
    return output.getvalue()


def test_measurement_ingestion_to_analytics_and_persistent_alert_acknowledgement(api_client):
    """Exercise upload -> database read -> SPC/drift -> alert -> acknowledgement."""
    upload = api_client.post(
        "/api/measurements/ingest",
        files={
            "file": (
                "integration_measurements.csv",
                build_trending_measurements_csv().encode("utf-8"),
                "text/csv",
            )
        },
    )
    assert upload.status_code == 200
    upload_result = upload.json()
    assert upload_result["rows_received"] == 60
    assert upload_result["rows_inserted"] == 60
    assert upload_result["rows_skipped"] == 0

    summary = api_client.get("/api/summary")
    assert summary.status_code == 200
    assert summary.json()["total_measurements"] == 60
    assert summary.json()["station_count"] == 1

    stored_rows = api_client.get(
        "/api/measurements",
        params={"station_id": "OPT-INT-01", "limit": 100},
    )
    assert stored_rows.status_code == 200
    assert len(stored_rows.json()) == 60

    chart = api_client.get(
        "/api/analytics/control-chart",
        params={"station_id": "OPT-INT-01", "metric_name": "optical_alignment"},
    )
    assert chart.status_code == 200
    assert chart.json()["measurement_count"] == 60
    assert chart.json()["individuals"]["out_of_control_count"] > 0

    drift = api_client.get(
        "/api/analytics/drift",
        params={"station_id": "OPT-INT-01", "metric_name": "optical_alignment"},
    )
    assert drift.status_code == 200
    assert drift.json()["drift_detected"] is True
    assert drift.json()["direction"] == "increasing"

    alerts_response = api_client.get("/api/alerts")
    assert alerts_response.status_code == 200
    alerts = alerts_response.json()["alerts"]
    drift_key = "drift:OPT-INT-01:optical_alignment"
    control_key = "control-chart:OPT-INT-01:optical_alignment"
    alert_keys = {item["alert_key"] for item in alerts}
    assert drift_key in alert_keys
    assert control_key in alert_keys

    acknowledgement = api_client.post(
        f"/api/alerts/{drift_key}/acknowledge",
        json={"acknowledged_by": "INTEGRATION-TEST", "note": "Verified end-to-end."},
    )
    assert acknowledgement.status_code == 200
    assert acknowledgement.json()["acknowledged"] is True

    refreshed_alerts = api_client.get("/api/alerts")
    assert refreshed_alerts.status_code == 200
    refreshed_summary = refreshed_alerts.json()
    acknowledged_drift = next(
        item for item in refreshed_summary["alerts"] if item["alert_key"] == drift_key
    )
    assert acknowledged_drift["acknowledged"] is True
    assert acknowledged_drift["acknowledged_by"] == "INTEGRATION-TEST"
    assert refreshed_summary["acknowledged_count"] == 1
    assert refreshed_summary["open_count"] >= 1


def test_schema_and_invalid_row_findings_flow_into_quality_summary_and_alerts(api_client):
    """Verify ingestion warnings and rejected rows become quality findings/alerts."""
    output = io.StringIO()
    columns = [
        "timestamp", "station_id", "instrument_id", "operator_id", "sample_id",
        "metric_name", "measured_value", "unit", "spec_lower", "spec_upper",
        "unexpected_revision",
    ]
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    base = {
        "station_id": "OPT-QUALITY-01",
        "instrument_id": "INS-QUALITY-01",
        "operator_id": "OP-QUALITY-01",
        "metric_name": "optical_alignment",
        "unit": "um",
        "spec_lower": "47",
        "spec_upper": "53",
        "unexpected_revision": "v2",
    }
    writer.writerow(
        {
            **base,
            "timestamp": "2026-06-01T09:00:00Z",
            "sample_id": "QUALITY-VALID-01",
            "measured_value": "50.1",
        }
    )
    writer.writerow(
        {
            **base,
            "timestamp": "2026-06-01T09:01:00Z",
            "sample_id": "QUALITY-INVALID-01",
            "measured_value": "not-a-number",
        }
    )

    upload = api_client.post(
        "/api/measurements/ingest",
        files={"file": ("quality_findings.csv", output.getvalue().encode(), "text/csv")},
    )
    assert upload.status_code == 200
    result = upload.json()
    assert result["rows_received"] == 2
    assert result["rows_inserted"] == 1
    assert result["rows_skipped"] == 1
    assert any("Unexpected column" in item for item in result["warnings"])

    quality = api_client.get("/api/data-quality/summary")
    assert quality.status_code == 200
    quality_result = quality.json()
    assert quality_result["measurement_count"] == 1
    assert quality_result["schema_drift_batch_count"] == 1
    assert quality_result["rows_skipped_total"] == 1

    alerts = api_client.get("/api/alerts").json()["alerts"]
    keys = {item["alert_key"] for item in alerts}
    assert "schema-drift:batch:1" in keys
    assert "invalid-rows:batch:1" in keys


def test_instrument_calibration_and_service_lifecycle_is_retrievable(api_client):
    """Exercise instrument registration, calibration, service, and history APIs."""
    created = api_client.post(
        "/api/instruments",
        json={
            "instrument_id": "INS-INTEGRATION-01",
            "station_id": "OPT-INTEGRATION-01",
            "manufacturer": "Synthetic Instruments",
            "model": "TEST-100",
            "serial_number": "SYNTH-INT-001",
            "calibration_interval_days": 365,
        },
    )
    assert created.status_code == 201
    assert created.json()["calibration_status"] == "uncalibrated"

    calibrated_at = datetime.now(timezone.utc).replace(microsecond=0)
    calibration = api_client.post(
        "/api/instruments/INS-INTEGRATION-01/calibrations",
        json={
            "calibrated_at": calibrated_at.isoformat(),
            "result": "passed",
            "performed_by": "INTEGRATION-TEST",
            "certificate_ref": "SYNTH-CERT-INT-001",
            "notes": "Synthetic test record.",
        },
    )
    assert calibration.status_code == 201
    assert calibration.json()["result"] == "passed"
    assert calibration.json()["instrument"]["calibration_status"] == "current"

    service = api_client.post(
        "/api/instruments/INS-INTEGRATION-01/service-records",
        json={
            "event_date": calibrated_at.isoformat(),
            "event_type": "preventive maintenance",
            "status": "completed",
            "description": "Synthetic integration-test service event.",
            "performed_by": "INTEGRATION-TEST",
        },
    )
    assert service.status_code == 201

    history = api_client.get("/api/instruments/INS-INTEGRATION-01/history")
    assert history.status_code == 200
    history_result = history.json()
    assert history_result["instrument"]["calibration_status"] == "current"
    assert len(history_result["calibration_records"]) == 1
    assert history_result["calibration_records"][0]["certificate_ref"] == "SYNTH-CERT-INT-001"
    assert len(history_result["service_records"]) == 1
    assert history_result["service_records"][0]["status"] == "completed"

    calibration_summary = api_client.get("/api/calibration/summary")
    assert calibration_summary.status_code == 200
    assert calibration_summary.json()["current_count"] == 1
