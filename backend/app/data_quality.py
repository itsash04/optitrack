from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .analytics import calculate_drift, calculate_imr_chart
from .calibration import as_utc, calibration_status
from .models import IngestionBatch, Measurement
from .operations_models import AlertAcknowledgement, CalibrationRecord, Instrument


def _iso(value: datetime | None) -> str | None:
    normalized = as_utc(value)
    return normalized.isoformat() if normalized else None


def _duplicate_groups(db: Session) -> list[dict[str, Any]]:
    """Find repeated copies of the same station/instrument/sample/metric/time observation."""
    rows = db.execute(
        select(
            Measurement.station_id,
            Measurement.instrument_id,
            Measurement.sample_id,
            Measurement.metric_name,
            Measurement.measured_at,
            func.count(Measurement.id).label("record_count"),
        )
        .group_by(
            Measurement.station_id,
            Measurement.instrument_id,
            Measurement.sample_id,
            Measurement.metric_name,
            Measurement.measured_at,
        )
        .having(func.count(Measurement.id) > 1)
    ).all()
    return [
        {
            "station_id": row.station_id,
            "instrument_id": row.instrument_id,
            "sample_id": row.sample_id,
            "metric_name": row.metric_name,
            "measured_at": _iso(row.measured_at),
            "record_count": int(row.record_count),
            "excess_count": int(row.record_count) - 1,
        }
        for row in rows
    ]


def build_data_quality_summary(db: Session) -> dict[str, Any]:
    total = int(db.scalar(select(func.count(Measurement.id))) or 0)
    batches = db.scalars(select(IngestionBatch).order_by(IngestionBatch.id.desc())).all()

    empty_string = lambda column: or_(column.is_(None), func.trim(column) == "")
    metadata_issue_filter = or_(
        empty_string(Measurement.station_id),
        empty_string(Measurement.instrument_id),
        empty_string(Measurement.operator_id),
        empty_string(Measurement.sample_id),
        empty_string(Measurement.metric_name),
        empty_string(Measurement.unit),
    )
    missing_metadata_count = int(
        db.scalar(select(func.count(Measurement.id)).where(metadata_issue_filter)) or 0
    )
    invalid_spec_count = int(
        db.scalar(select(func.count(Measurement.id)).where(Measurement.spec_lower >= Measurement.spec_upper)) or 0
    )
    out_of_spec_count = int(
        db.scalar(
            select(func.count(Measurement.id)).where(
                (Measurement.measured_value < Measurement.spec_lower)
                | (Measurement.measured_value > Measurement.spec_upper)
            )
        ) or 0
    )
    measured_values = db.scalars(select(Measurement.measured_value)).all()
    non_finite_count = 0
    for value in measured_values:
        try:
            non_finite_count += not isfinite(float(value))
        except (TypeError, ValueError):
            non_finite_count += 1
    duplicates = _duplicate_groups(db)
    duplicate_excess_count = sum(item["excess_count"] for item in duplicates)

    schema_drift_batches = 0
    missing_column_batches = 0
    warning_batches = 0
    skipped_rows_total = 0
    rows_received_total = 0
    rows_inserted_total = 0
    for batch in batches:
        warnings = batch.warnings or []
        warning_batches += bool(warnings)
        schema_drift_batches += any("Unexpected column" in str(item) for item in warnings)
        missing_column_batches += any("Required column(s) missing" in str(item) for item in warnings)
        skipped_rows_total += int(batch.rows_skipped or 0)
        rows_received_total += int(batch.rows_received or 0)
        rows_inserted_total += int(batch.rows_inserted or 0)

    issue_count = missing_metadata_count + invalid_spec_count + non_finite_count
    completeness_rate = round(max(0.0, (total - missing_metadata_count) / total) * 100, 2) if total else 100.0

    checks = [
        {
            "check_id": "required_metadata",
            "label": "Required metadata completeness",
            "status": "critical" if missing_metadata_count else "healthy",
            "issue_count": missing_metadata_count,
            "message": "Required station, instrument, operator, sample, metric, and unit fields must be populated.",
        },
        {
            "check_id": "schema_consistency",
            "label": "Schema consistency",
            "status": "critical" if missing_column_batches else ("warning" if schema_drift_batches else "healthy"),
            "issue_count": schema_drift_batches + missing_column_batches,
            "message": "Unexpected columns indicate possible schema drift; missing required columns need investigation.",
        },
        {
            "check_id": "duplicate_observations",
            "label": "Duplicate observations",
            "status": "warning" if duplicate_excess_count else "healthy",
            "issue_count": duplicate_excess_count,
            "message": "Duplicate identity is based on station, instrument, sample, metric, and timestamp.",
        },
        {
            "check_id": "numeric_validity",
            "label": "Numeric and specification validity",
            "status": "critical" if (invalid_spec_count or non_finite_count) else "healthy",
            "issue_count": invalid_spec_count + non_finite_count,
            "message": "Measurement values must be finite and lower specification limits must be below upper limits.",
        },
        {
            "check_id": "specification_compliance",
            "label": "Specification compliance",
            "status": "warning" if out_of_spec_count else "healthy",
            "issue_count": out_of_spec_count,
            "message": "Readings outside engineering specification limits are grouped into station alerts.",
        },
        {
            "check_id": "ingestion_validation",
            "label": "Ingestion row validation",
            "status": "warning" if skipped_rows_total else "healthy",
            "issue_count": skipped_rows_total,
            "message": "Rows that fail required-field, timestamp, or numeric validation are skipped and recorded in the batch report.",
        },
    ]

    critical_checks = sum(1 for item in checks if item["status"] == "critical")
    warning_checks = sum(1 for item in checks if item["status"] == "warning")
    overall_status = "critical" if critical_checks else ("warning" if warning_checks else "healthy")

    return {
        "overall_status": overall_status,
        "measurement_count": total,
        "ingestion_batch_count": len(batches),
        "rows_received_total": rows_received_total,
        "rows_inserted_total": rows_inserted_total,
        "rows_skipped_total": skipped_rows_total,
        "completeness_rate": completeness_rate,
        "missing_metadata_count": missing_metadata_count,
        "invalid_spec_count": invalid_spec_count,
        "non_finite_measurement_count": non_finite_count,
        "duplicate_group_count": len(duplicates),
        "duplicate_excess_count": duplicate_excess_count,
        "schema_drift_batch_count": int(schema_drift_batches),
        "missing_column_batch_count": int(missing_column_batches),
        "warning_batch_count": int(warning_batches),
        "out_of_spec_count": out_of_spec_count,
        "checks": checks,
        "data_notice": "Quality checks are computed from the locally stored synthetic demonstration dataset and ingestion reports.",
    }


def build_alerts(db: Session) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    def add(key: str, category: str, severity: str, title: str, message: str, source: str, created_at: datetime | None = None, details: dict[str, Any] | None = None) -> None:
        alerts.append({
            "alert_key": key,
            "category": category,
            "severity": severity,
            "title": title,
            "message": message,
            "source": source,
            "created_at": _iso(created_at),
            "details": details or {},
            "acknowledged": False,
            "acknowledged_by": None,
            "acknowledged_at": None,
            "acknowledgement_note": None,
        })

    # Batch-level schema and row-validation events.
    batches = db.scalars(select(IngestionBatch).order_by(IngestionBatch.id.desc()).limit(200)).all()
    for batch in batches:
        warnings = [str(item) for item in (batch.warnings or [])]
        if any("Unexpected column" in item for item in warnings):
            add(
                f"schema-drift:batch:{batch.id}", "data_quality", "warning", "Unexpected input columns detected",
                f"{batch.filename} contains columns not in the current measurement schema. Review the source contract before relying on the new fields.",
                f"Ingestion batch #{batch.id}", batch.created_at,
                {"batch_id": batch.id, "filename": batch.filename, "warnings": warnings},
            )
        if any("Required column(s) missing" in item for item in warnings):
            add(
                f"missing-schema:batch:{batch.id}", "data_quality", "critical", "Required columns missing from upload",
                f"{batch.filename} did not include every required measurement column. Rows from this batch may not be usable.",
                f"Ingestion batch #{batch.id}", batch.created_at,
                {"batch_id": batch.id, "filename": batch.filename, "warnings": warnings},
            )
        if any("Duplicate observation identities detected" in item for item in warnings):
            duplicate_warning = next(item for item in warnings if "Duplicate observation identities detected" in item)
            add(
                f"duplicate-upload:batch:{batch.id}", "data_quality", "warning", "Duplicate observations in upload",
                duplicate_warning,
                f"Ingestion batch #{batch.id}", batch.created_at,
                {"batch_id": batch.id, "filename": batch.filename, "warning": duplicate_warning},
            )
        if int(batch.rows_skipped or 0) > 0:
            add(
                f"invalid-rows:batch:{batch.id}", "data_quality", "warning", "Invalid rows skipped during ingestion",
                f"{batch.rows_skipped} of {batch.rows_received} rows were rejected during validation in {batch.filename}.",
                f"Ingestion batch #{batch.id}", batch.created_at,
                {"batch_id": batch.id, "filename": batch.filename, "rows_received": batch.rows_received, "rows_skipped": batch.rows_skipped, "errors": (batch.errors or [])[:10]},
            )

    # Record-level quality issues.
    for duplicate in _duplicate_groups(db):
        key = "duplicate:" + ":".join([
            duplicate["station_id"], duplicate["instrument_id"], duplicate["sample_id"], duplicate["metric_name"],
        ])
        add(
            key, "data_quality", "warning", "Duplicate measurement identity detected",
            f"{duplicate['excess_count']} excess record(s) share the same station, instrument, sample, metric, and timestamp identity.",
            duplicate["station_id"], details=duplicate,
        )

    out_of_spec_rows = db.execute(
        select(
            Measurement.station_id,
            Measurement.metric_name,
            func.count(Measurement.id).label("issue_count"),
        )
        .where(
            (Measurement.measured_value < Measurement.spec_lower)
            | (Measurement.measured_value > Measurement.spec_upper)
        )
        .group_by(Measurement.station_id, Measurement.metric_name)
    ).all()
    for row in out_of_spec_rows:
        add(
            f"out-of-spec:{row.station_id}:{row.metric_name}", "process_quality", "warning", "Measurements outside specification",
            f"{row.issue_count} reading(s) at {row.station_id} are outside the stored engineering specification limits for {row.metric_name.replace('_', ' ')}.",
            row.station_id, details={"station_id": row.station_id, "metric_name": row.metric_name, "out_of_spec_count": int(row.issue_count)},
        )

    missing_metadata = int(
        db.scalar(select(func.count(Measurement.id)).where(or_(
            Measurement.station_id.is_(None), func.trim(Measurement.station_id) == "",
            Measurement.instrument_id.is_(None), func.trim(Measurement.instrument_id) == "",
            Measurement.operator_id.is_(None), func.trim(Measurement.operator_id) == "",
            Measurement.sample_id.is_(None), func.trim(Measurement.sample_id) == "",
            Measurement.metric_name.is_(None), func.trim(Measurement.metric_name) == "",
            Measurement.unit.is_(None), func.trim(Measurement.unit) == "",
        ))) or 0
    )
    if missing_metadata:
        add("missing-metadata:measurements", "data_quality", "critical", "Required measurement metadata missing", f"{missing_metadata} stored measurement row(s) have missing required text fields.", "Measurement store", details={"issue_count": missing_metadata})

    invalid_specs = int(db.scalar(select(func.count(Measurement.id)).where(Measurement.spec_lower >= Measurement.spec_upper)) or 0)
    if invalid_specs:
        add("invalid-specs:measurements", "data_quality", "critical", "Invalid specification limits found", f"{invalid_specs} stored row(s) have lower specification limits greater than or equal to upper limits.", "Measurement store", details={"issue_count": invalid_specs})

    stored_values = db.scalars(select(Measurement.measured_value)).all()
    non_finite_count = 0
    for value in stored_values:
        try:
            non_finite_count += not isfinite(float(value))
        except (TypeError, ValueError):
            non_finite_count += 1
    if non_finite_count:
        add("non-finite-values:measurements", "data_quality", "critical", "Non-finite measurement values found", f"{non_finite_count} stored measurement value(s) are not finite numbers.", "Measurement store", details={"issue_count": non_finite_count})

    # Process-monitoring alerts are generated from the same analytics used by the dashboard.
    station_metric_pairs = db.execute(
        select(Measurement.station_id, Measurement.metric_name).distinct().order_by(Measurement.station_id, Measurement.metric_name)
    ).all()
    for station_id, metric_name in station_metric_pairs:
        rows = db.scalars(
            select(Measurement)
            .where(Measurement.station_id == station_id, Measurement.metric_name == metric_name)
            .order_by(Measurement.measured_at.asc(), Measurement.id.asc())
        ).all()
        if len(rows) < 3:
            continue
        try:
            chart = calculate_imr_chart(rows)
            i_count = int(chart.get("individuals", {}).get("out_of_control_count", 0))
            mr_count = int(chart.get("moving_range", {}).get("out_of_control_count", 0))
            if i_count or mr_count:
                add(
                    f"control-chart:{station_id}:{metric_name}", "process_monitoring", "warning", "Control-chart signals detected",
                    f"{station_id} has {i_count} I-chart signal(s) and {mr_count} moving-range signal(s) for {metric_name.replace('_', ' ')}.",
                    station_id, rows[-1].measured_at,
                    {"station_id": station_id, "metric_name": metric_name, "i_chart_signals": i_count, "moving_range_signals": mr_count},
                )
        except (ValueError, KeyError, TypeError):
            pass
        try:
            drift = calculate_drift(rows, slope_threshold_per_hour=0.25)
            if drift.get("drift_detected"):
                add(
                    f"drift:{station_id}:{metric_name}", "process_monitoring", "warning", "Measurement drift detected",
                    f"{station_id} exceeds the configured trend and window-shift thresholds for {metric_name.replace('_', ' ')}.",
                    station_id, rows[-1].measured_at,
                    {"station_id": station_id, "metric_name": metric_name, "slope_per_hour": drift.get("slope_per_hour"), "r_squared": drift.get("r_squared"), "late_minus_early_mean": drift.get("late_minus_early_mean")},
                )
        except (ValueError, KeyError, TypeError):
            pass

    # Calibration lifecycle alerts use the latest recorded calibration result and due date.
    instruments = db.scalars(select(Instrument).where(Instrument.active.is_(True)).order_by(Instrument.instrument_id)).all()
    now = datetime.now(timezone.utc)
    for instrument in instruments:
        latest = db.scalar(
            select(CalibrationRecord)
            .where(CalibrationRecord.instrument_id == instrument.instrument_id)
            .order_by(CalibrationRecord.calibrated_at.desc(), CalibrationRecord.id.desc())
            .limit(1)
        )
        due = as_utc(instrument.next_calibration_due_at)
        status = calibration_status(due, now, latest.result if latest else None)
        if status == "current":
            continue
        severity = "critical" if status in {"overdue", "uncalibrated", "calibration_failed"} else "warning"
        labels = {
            "overdue": ("Instrument calibration overdue", f"{instrument.instrument_id} at {instrument.station_id} is past its calibration due date."),
            "uncalibrated": ("Instrument has no calibration record", f"{instrument.instrument_id} at {instrument.station_id} is registered but has no calibration record."),
            "calibration_failed": ("Latest instrument calibration failed", f"The latest calibration for {instrument.instrument_id} did not pass."),
            "due_soon": ("Instrument calibration due soon", f"{instrument.instrument_id} at {instrument.station_id} is due within 30 days."),
        }
        title, message = labels[status]
        add(
            f"calibration:{instrument.instrument_id}:{status}", "calibration", severity, title, message,
            instrument.instrument_id, due,
            {"instrument_id": instrument.instrument_id, "station_id": instrument.station_id, "calibration_status": status, "days_until_due": (due.date() - now.date()).days if due else None},
        )

    # Persistent acknowledgement state is joined to the current alert set.
    acknowledgements = {
        item.alert_key: item
        for item in db.scalars(select(AlertAcknowledgement)).all()
    }
    for alert in alerts:
        ack = acknowledgements.get(alert["alert_key"])
        if ack:
            alert["acknowledged"] = True
            alert["acknowledged_by"] = ack.acknowledged_by
            alert["acknowledged_at"] = _iso(ack.acknowledged_at)
            alert["acknowledgement_note"] = ack.note

    severity_order = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda item: (item["acknowledged"], severity_order.get(item["severity"], 9), item["category"], item["source"]))
    return alerts


def build_alert_summary(db: Session) -> dict[str, Any]:
    alerts = build_alerts(db)
    open_alerts = [item for item in alerts if not item["acknowledged"]]
    return {
        "total_count": len(alerts),
        "open_count": len(open_alerts),
        "acknowledged_count": len(alerts) - len(open_alerts),
        "critical_count": sum(1 for item in open_alerts if item["severity"] == "critical"),
        "warning_count": sum(1 for item in open_alerts if item["severity"] == "warning"),
        "alerts": alerts,
        "data_notice": "Alerts are rule-generated from synthetic demonstration measurements, ingestion reports, and simulated instrument records.",
    }
