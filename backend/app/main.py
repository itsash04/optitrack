from __future__ import annotations

import csv
import io
import json
from math import isfinite
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .analytics import calculate_drift, calculate_imr_chart, calculate_process_capability
from .config import APP_NAME, APP_VERSION, MAX_ROWS_PER_UPLOAD, MAX_UPLOAD_BYTES
from .database import Base, engine, get_db
from .ingestion import normalize_measurement, parse_payload
from .models import IngestionBatch, Measurement
from .gauge_rr import calculate_crossed_gauge_rr
from .gauge_rr_models import GaugeRRMeasurement
from .operations_models import (
    AlertAcknowledgement,
    CalibrationRecord,
    Instrument,
    ServiceRecord,
    StationComparisonMeasurement,
)
from .operations_schemas import AlertAcknowledge, CalibrationCreate, InstrumentCreate, ServiceRecordCreate
from .station_comparison import calculate_station_comparison
from .calibration import as_utc, calibration_status
from .data_quality import build_alert_summary, build_alerts, build_data_quality_summary


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=APP_NAME,
    version="0.7.0",
    description=(
        "A simulated optical measurement data platform for ingestion, quality checks, "
        "station analytics, and process monitoring. Uploaded demo data is not real instrument data."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": APP_NAME, "version": APP_VERSION}


@app.post("/api/measurements/ingest")
async def ingest_measurements(file: UploadFile = File(...), db: Session = Depends(get_db)):
    filename = file.filename or "uploaded_file"
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds the 10 MB limit.")

    try:
        rows, warnings = parse_payload(filename, content)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if len(rows) > MAX_ROWS_PER_UPLOAD:
        raise HTTPException(status_code=413, detail=f"Upload exceeds the {MAX_ROWS_PER_UPLOAD:,}-row limit.")

    batch = IngestionBatch(filename=filename, rows_received=len(rows), warnings=warnings, errors=[])
    db.add(batch)
    db.flush()

    accepted = []
    errors = []
    for index, row in enumerate(rows, start=2):
        try:
            accepted.append(Measurement(**normalize_measurement(row, filename)))
        except (TypeError, ValueError) as exc:
            errors.append({"row": index, "error": str(exc)})

    # Flag repeated observation identities in the same upload without silently
    # discarding data. The quality workspace makes the issue reviewable.
    identity_counts = {}
    for item in accepted:
        identity = (item.station_id, item.instrument_id, item.sample_id, item.metric_name, item.measured_at)
        identity_counts[identity] = identity_counts.get(identity, 0) + 1
    duplicate_excess = sum(count - 1 for count in identity_counts.values() if count > 1)
    if duplicate_excess:
        batch.warnings = [*(batch.warnings or []), f"Duplicate observation identities detected within this upload: {duplicate_excess} excess row(s)."]

    if accepted:
        db.add_all(accepted)
    batch.rows_inserted = len(accepted)
    batch.rows_skipped = len(errors)
    batch.errors = errors[:100]
    if len(errors) > 100:
        batch.warnings = [*batch.warnings, f"Only the first 100 of {len(errors)} row errors are stored in the ingestion report."]
    db.commit()

    return {
        "batch_id": batch.id,
        "filename": filename,
        "rows_received": batch.rows_received,
        "rows_inserted": batch.rows_inserted,
        "rows_skipped": batch.rows_skipped,
        "warnings": batch.warnings,
        "errors": errors[:20],
    }


@app.get("/api/measurements")
def list_measurements(
    station_id: str | None = None,
    metric_name: str | None = None,
    limit: int = 500,
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 5000))
    query = select(Measurement).order_by(Measurement.measured_at.desc())
    if station_id:
        query = query.where(Measurement.station_id == station_id.strip().upper().replace(" ", "-"))
    if metric_name:
        query = query.where(Measurement.metric_name == metric_name.strip().lower().replace(" ", "_"))
    rows = db.scalars(query.limit(limit)).all()
    return [
        {
            "id": item.id,
            "timestamp": item.measured_at.isoformat(),
            "station_id": item.station_id,
            "instrument_id": item.instrument_id,
            "operator_id": item.operator_id,
            "sample_id": item.sample_id,
            "metric_name": item.metric_name,
            "measured_value": item.measured_value,
            "unit": item.unit,
            "spec_lower": item.spec_lower,
            "spec_upper": item.spec_upper,
            "batch_id": item.batch_id,
            "source_file": item.source_file,
        }
        for item in rows
    ]


@app.get("/api/stations")
def list_stations(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            Measurement.station_id,
            func.count(Measurement.id).label("measurement_count"),
            func.count(func.distinct(Measurement.metric_name)).label("metric_count"),
        )
        .group_by(Measurement.station_id)
        .order_by(Measurement.station_id)
    ).all()
    return [
        {"station_id": row.station_id, "measurement_count": row.measurement_count, "metric_count": row.metric_count}
        for row in rows
    ]


@app.get("/api/summary")
def summary(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(Measurement.id))) or 0
    station_count = db.scalar(select(func.count(func.distinct(Measurement.station_id)))) or 0
    metric_count = db.scalar(select(func.count(func.distinct(Measurement.metric_name)))) or 0
    avg_value = db.scalar(select(func.avg(Measurement.measured_value)))
    out_of_spec = db.scalar(
        select(func.count(Measurement.id)).where(
            (Measurement.measured_value < Measurement.spec_lower)
            | (Measurement.measured_value > Measurement.spec_upper)
        )
    ) or 0
    latest = db.scalar(select(func.max(Measurement.measured_at)))
    return {
        "total_measurements": total,
        "station_count": station_count,
        "metric_count": metric_count,
        "average_measured_value": round(float(avg_value), 4) if avg_value is not None else None,
        "out_of_spec_count": out_of_spec,
        "out_of_spec_rate": round(out_of_spec / total, 4) if total else 0.0,
        "latest_measurement_at": latest.isoformat() if latest else None,
        "data_notice": "Demo measurements are synthetic and do not represent real optical instruments or production systems.",
    }


@app.get("/api/ingestion-batches")
def ingestion_batches(limit: int = 20, db: Session = Depends(get_db)):
    rows = db.scalars(select(IngestionBatch).order_by(IngestionBatch.id.desc()).limit(max(1, min(limit, 100)))).all()
    return [
        {
            "id": row.id,
            "filename": row.filename,
            "rows_received": row.rows_received,
            "rows_inserted": row.rows_inserted,
            "rows_skipped": row.rows_skipped,
            "warnings": row.warnings,
            "errors": row.errors,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]

@app.get("/api/data-quality/summary")
def data_quality_summary(db: Session = Depends(get_db)):
    return build_data_quality_summary(db)


@app.get("/api/alerts")
def list_alerts(db: Session = Depends(get_db)):
    return build_alert_summary(db)


@app.post("/api/alerts/{alert_key}/acknowledge")
def acknowledge_alert(alert_key: str, payload: AlertAcknowledge, db: Session = Depends(get_db)):
    normalized_key = alert_key.strip()
    current_alerts = {item["alert_key"]: item for item in build_alerts(db)}
    if normalized_key not in current_alerts:
        raise HTTPException(status_code=404, detail="This alert is no longer active or does not exist.")

    acknowledgement = db.get(AlertAcknowledgement, normalized_key)
    if acknowledgement is None:
        acknowledgement = AlertAcknowledgement(
            alert_key=normalized_key,
            acknowledged_by=payload.acknowledged_by.strip(),
            note=payload.note.strip() if payload.note else None,
        )
        db.add(acknowledgement)
    else:
        acknowledgement.acknowledged_by = payload.acknowledged_by.strip()
        acknowledgement.note = payload.note.strip() if payload.note else None
        acknowledgement.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(acknowledgement)
    return {
        "alert_key": acknowledgement.alert_key,
        "acknowledged": True,
        "acknowledged_by": acknowledgement.acknowledged_by,
        "acknowledged_at": as_utc(acknowledgement.acknowledged_at).isoformat(),
        "note": acknowledgement.note,
    }


def _analytics_rows(station_id: str, metric_name: str, db: Session):
    normalized_station = station_id.strip().upper().replace(" ", "-")
    normalized_metric = metric_name.strip().lower().replace(" ", "_")
    rows = db.scalars(
        select(Measurement)
        .where(
            Measurement.station_id == normalized_station,
            Measurement.metric_name == normalized_metric,
        )
        .order_by(Measurement.measured_at.asc(), Measurement.id.asc())
    ).all()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No measurements found for station '{normalized_station}' and metric '{normalized_metric}'.",
        )
    return normalized_station, normalized_metric, rows


@app.get("/api/analytics/control-chart")
def control_chart(
    station_id: str = Query(..., min_length=1),
    metric_name: str = Query("optical_alignment", min_length=1),
    db: Session = Depends(get_db),
):
    station, metric, rows = _analytics_rows(station_id, metric_name, db)
    try:
        result = calculate_imr_chart(rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"station_id": station, "metric_name": metric, **result}


@app.get("/api/analytics/process-capability")
def process_capability(
    station_id: str = Query(..., min_length=1),
    metric_name: str = Query("optical_alignment", min_length=1),
    db: Session = Depends(get_db),
):
    station, metric, rows = _analytics_rows(station_id, metric_name, db)
    try:
        result = calculate_process_capability(rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"station_id": station, "metric_name": metric, **result}


@app.get("/api/analytics/drift")
def drift_analysis(
    station_id: str = Query(..., min_length=1),
    metric_name: str = Query("optical_alignment", min_length=1),
    slope_threshold_per_hour: float = Query(0.25, gt=0),
    db: Session = Depends(get_db),
):
    station, metric, rows = _analytics_rows(station_id, metric_name, db)
    try:
        result = calculate_drift(rows, slope_threshold_per_hour=slope_threshold_per_hour)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"station_id": station, "metric_name": metric, **result}



GAUGE_RR_REQUIRED_COLUMNS = {
    "study_id", "timestamp", "station_id", "instrument_id", "operator_id",
    "part_id", "trial", "metric_name", "measured_value", "unit",
    "spec_lower", "spec_upper",
}


@app.post("/api/gauge-rr/studies/ingest")
async def ingest_gauge_rr_study(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Ingest a dedicated, balanced crossed Gauge R&R study CSV."""
    filename = file.filename or "gauge_rr_study.csv"
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds the 10 MB limit.")
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(decoded))
    headers = set(reader.fieldnames or [])
    missing = sorted(GAUGE_RR_REQUIRED_COLUMNS - headers)
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required CSV columns: {', '.join(missing)}")
    raw_rows = list(reader)
    if not raw_rows:
        raise HTTPException(status_code=400, detail="The uploaded Gauge R&R CSV contains no data rows.")
    if len(raw_rows) > MAX_ROWS_PER_UPLOAD:
        raise HTTPException(status_code=413, detail=f"Upload exceeds the {MAX_ROWS_PER_UPLOAD:,}-row limit.")

    study_ids = {str(row.get("study_id", "")).strip() for row in raw_rows}
    if len(study_ids) != 1 or not next(iter(study_ids)):
        raise HTTPException(status_code=400, detail="A single non-empty study_id is required per upload.")
    study_id = next(iter(study_ids))
    existing = db.scalar(
        select(func.count(GaugeRRMeasurement.id)).where(GaugeRRMeasurement.study_id == study_id)
    ) or 0
    if existing:
        raise HTTPException(status_code=409, detail=f"Study '{study_id}' already exists. Use a new study_id for a new upload.")

    accepted = []
    errors = []
    for row_number, row in enumerate(raw_rows, start=2):
        try:
            timestamp_text = str(row["timestamp"]).strip()
            measured_at = datetime.fromisoformat(timestamp_text.replace("Z", "+00:00"))
            measured_value = float(row["measured_value"])
            spec_lower = float(row["spec_lower"])
            spec_upper = float(row["spec_upper"])
            trial = int(row["trial"])
            if not all(isfinite(value) for value in (measured_value, spec_lower, spec_upper)):
                raise ValueError("Measurement and specification values must be finite numbers.")
            if spec_lower >= spec_upper:
                raise ValueError("spec_lower must be less than spec_upper.")
            if trial < 1:
                raise ValueError("trial must be a positive integer.")
            required_text = [row[key].strip() for key in ("station_id", "instrument_id", "operator_id", "part_id", "metric_name", "unit")]
            if any(not value for value in required_text):
                raise ValueError("Station, instrument, operator, part, metric, and unit fields cannot be empty.")
            accepted.append(GaugeRRMeasurement(
                study_id=study_id,
                measured_at=measured_at,
                station_id=row["station_id"].strip().upper(),
                instrument_id=row["instrument_id"].strip().upper(),
                operator_id=row["operator_id"].strip().upper(),
                part_id=row["part_id"].strip().upper(),
                trial=trial,
                metric_name=row["metric_name"].strip().lower().replace(" ", "_"),
                measured_value=measured_value,
                unit=row["unit"].strip(),
                spec_lower=spec_lower,
                spec_upper=spec_upper,
            ))
        except (KeyError, TypeError, ValueError) as exc:
            errors.append({"row": row_number, "error": str(exc)})

    if errors:
        raise HTTPException(status_code=422, detail={"message": "The study file contains invalid rows; no records were inserted.", "errors": errors[:20], "error_count": len(errors)})

    db.add_all(accepted)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate part/operator/trial rows found in this study.") from exc

    return {
        "study_id": study_id,
        "filename": filename,
        "rows_received": len(raw_rows),
        "rows_inserted": len(accepted),
        "parts": len({row.part_id for row in accepted}),
        "operators": len({row.operator_id for row in accepted}),
        "trials": len({row.trial for row in accepted}),
        "data_notice": "All Gauge R&R study records are synthetic demonstration data.",
    }


@app.get("/api/gauge-rr/studies")
def list_gauge_rr_studies(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            GaugeRRMeasurement.study_id,
            GaugeRRMeasurement.station_id,
            GaugeRRMeasurement.instrument_id,
            GaugeRRMeasurement.metric_name,
            func.count(GaugeRRMeasurement.id).label("measurement_count"),
            func.count(func.distinct(GaugeRRMeasurement.part_id)).label("part_count"),
            func.count(func.distinct(GaugeRRMeasurement.operator_id)).label("operator_count"),
            func.count(func.distinct(GaugeRRMeasurement.trial)).label("trial_count"),
        )
        .group_by(
            GaugeRRMeasurement.study_id,
            GaugeRRMeasurement.station_id,
            GaugeRRMeasurement.instrument_id,
            GaugeRRMeasurement.metric_name,
        )
        .order_by(GaugeRRMeasurement.study_id)
    ).all()
    return [
        {
            "study_id": row.study_id,
            "station_id": row.station_id,
            "instrument_id": row.instrument_id,
            "metric_name": row.metric_name,
            "measurement_count": row.measurement_count,
            "part_count": row.part_count,
            "operator_count": row.operator_count,
            "trial_count": row.trial_count,
        }
        for row in rows
    ]


@app.get("/api/analytics/gauge-rr")
def gauge_rr_analysis(
    study_id: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    normalized_study = study_id.strip()
    rows = db.scalars(
        select(GaugeRRMeasurement)
        .where(GaugeRRMeasurement.study_id == normalized_study)
        .order_by(GaugeRRMeasurement.measured_at.asc(), GaugeRRMeasurement.id.asc())
    ).all()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No Gauge R&R observations found for study '{normalized_study}'.")
    try:
        result = calculate_crossed_gauge_rr(rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"study_id": normalized_study, **result}


# ---------------------------------------------------------------------------
# Paired station comparison studies
# ---------------------------------------------------------------------------

STATION_COMPARISON_REQUIRED_COLUMNS = {
    "study_id", "timestamp", "station_id", "instrument_id", "sample_id",
    "metric_name", "measured_value", "unit", "spec_lower", "spec_upper",
}


@app.post("/api/station-comparison/studies/ingest")
async def ingest_station_comparison_study(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Ingest paired synthetic station measurements for correlation/agreement analysis."""
    filename = file.filename or "station_comparison.csv"
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Upload exceeds the 10 MB limit.")
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.") from exc
    reader = csv.DictReader(io.StringIO(decoded))
    headers = set(reader.fieldnames or [])
    missing = sorted(STATION_COMPARISON_REQUIRED_COLUMNS - headers)
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing required CSV columns: {', '.join(missing)}")
    raw_rows = list(reader)
    if not raw_rows:
        raise HTTPException(status_code=400, detail="The station comparison CSV contains no data rows.")
    if len(raw_rows) > MAX_ROWS_PER_UPLOAD:
        raise HTTPException(status_code=413, detail=f"Upload exceeds the {MAX_ROWS_PER_UPLOAD:,}-row limit.")

    study_ids = {str(row.get("study_id", "")).strip() for row in raw_rows}
    if len(study_ids) != 1 or not next(iter(study_ids)):
        raise HTTPException(status_code=400, detail="A single non-empty study_id is required per upload.")
    study_id = next(iter(study_ids))
    existing = db.scalar(select(func.count(StationComparisonMeasurement.id)).where(StationComparisonMeasurement.study_id == study_id)) or 0
    if existing:
        raise HTTPException(status_code=409, detail=f"Study '{study_id}' already exists. Use a new study_id for a new upload.")

    accepted = []
    seen = set()
    errors = []
    for row_number, row in enumerate(raw_rows, start=2):
        try:
            timestamp = datetime.fromisoformat(str(row["timestamp"]).strip().replace("Z", "+00:00"))
            measured_value = float(row["measured_value"])
            spec_lower = float(row["spec_lower"])
            spec_upper = float(row["spec_upper"])
            station_id = row["station_id"].strip().upper()
            instrument_id = row["instrument_id"].strip().upper()
            sample_id = row["sample_id"].strip().upper()
            metric_name = row["metric_name"].strip().lower().replace(" ", "_")
            unit = row["unit"].strip()
            if not all(isfinite(value) for value in (measured_value, spec_lower, spec_upper)):
                raise ValueError("Measurement and specification values must be finite numbers.")
            if spec_lower >= spec_upper:
                raise ValueError("spec_lower must be less than spec_upper.")
            if not all((station_id, instrument_id, sample_id, metric_name, unit)):
                raise ValueError("Station, instrument, sample, metric, and unit fields cannot be empty.")
            unique_key = (sample_id, station_id, metric_name)
            if unique_key in seen:
                raise ValueError(f"Duplicate station measurement for sample '{sample_id}'.")
            seen.add(unique_key)
            accepted.append(StationComparisonMeasurement(
                study_id=study_id, measured_at=timestamp, station_id=station_id,
                instrument_id=instrument_id, sample_id=sample_id, metric_name=metric_name,
                measured_value=measured_value, unit=unit, spec_lower=spec_lower, spec_upper=spec_upper,
            ))
        except (KeyError, TypeError, ValueError) as exc:
            errors.append({"row": row_number, "error": str(exc)})

    if errors:
        raise HTTPException(status_code=422, detail={"message": "The station comparison file contains invalid rows; no records were inserted.", "errors": errors[:20], "error_count": len(errors)})

    stations = {item.station_id for item in accepted}
    if len(stations) < 2:
        raise HTTPException(status_code=422, detail="A station comparison study must contain at least two stations.")
    db.add_all(accepted)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate sample/station/metric rows found in this study.") from exc

    return {
        "study_id": study_id,
        "filename": filename,
        "rows_received": len(raw_rows),
        "rows_inserted": len(accepted),
        "station_count": len(stations),
        "stations": sorted(stations),
        "sample_count": len({item.sample_id for item in accepted}),
        "data_notice": "All station comparison observations are synthetic demonstration data.",
    }


@app.get("/api/station-comparison/studies")
def list_station_comparison_studies(db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            StationComparisonMeasurement.study_id,
            func.count(StationComparisonMeasurement.id).label("measurement_count"),
            func.count(func.distinct(StationComparisonMeasurement.station_id)).label("station_count"),
            func.count(func.distinct(StationComparisonMeasurement.sample_id)).label("sample_count"),
            func.count(func.distinct(StationComparisonMeasurement.metric_name)).label("metric_count"),
        )
        .group_by(StationComparisonMeasurement.study_id)
        .order_by(StationComparisonMeasurement.study_id)
    ).all()
    result = []
    for row in rows:
        station_ids = db.scalars(
            select(StationComparisonMeasurement.station_id)
            .where(StationComparisonMeasurement.study_id == row.study_id)
            .distinct().order_by(StationComparisonMeasurement.station_id)
        ).all()
        metric_names = db.scalars(
            select(StationComparisonMeasurement.metric_name)
            .where(StationComparisonMeasurement.study_id == row.study_id)
            .distinct().order_by(StationComparisonMeasurement.metric_name)
        ).all()
        result.append({
            "study_id": row.study_id,
            "measurement_count": row.measurement_count,
            "station_count": row.station_count,
            "sample_count": row.sample_count,
            "metric_count": row.metric_count,
            "stations": station_ids,
            "metrics": metric_names,
        })
    return result


@app.get("/api/analytics/station-correlation")
def station_correlation(
    study_id: str = Query(..., min_length=1),
    reference_station_id: str = Query(..., min_length=1),
    comparison_station_id: str = Query(..., min_length=1),
    metric_name: str = Query("optical_alignment", min_length=1),
    db: Session = Depends(get_db),
):
    if reference_station_id.strip().upper() == comparison_station_id.strip().upper():
        raise HTTPException(status_code=422, detail="Choose two different stations for comparison.")
    rows = db.scalars(
        select(StationComparisonMeasurement)
        .where(
            StationComparisonMeasurement.study_id == study_id.strip(),
            StationComparisonMeasurement.metric_name == metric_name.strip().lower().replace(" ", "_"),
        )
        .order_by(StationComparisonMeasurement.sample_id.asc(), StationComparisonMeasurement.station_id.asc())
    ).all()
    if not rows:
        raise HTTPException(status_code=404, detail=f"No station comparison measurements found for study '{study_id}'.")
    try:
        result = calculate_station_comparison(rows, reference_station_id, comparison_station_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "study_id": study_id.strip(),
        "metric_name": metric_name.strip().lower().replace(" ", "_"),
        "unit": rows[0].unit,
        **result,
    }


# ---------------------------------------------------------------------------
# Instrument registry, calibration, and service history
# ---------------------------------------------------------------------------

def _utc(value: datetime | None) -> datetime | None:
    return as_utc(value)


def _instrument_payload(instrument: Instrument, db: Session) -> dict:
    due = _utc(instrument.next_calibration_due_at)
    last_record = db.scalar(
        select(CalibrationRecord)
        .where(CalibrationRecord.instrument_id == instrument.instrument_id)
        .order_by(CalibrationRecord.calibrated_at.desc(), CalibrationRecord.id.desc())
        .limit(1)
    )
    status = calibration_status(due, latest_result=last_record.result if last_record else None)
    now = datetime.now(timezone.utc)
    days_until_due = (due.date() - now.date()).days if due else None
    return {
        "instrument_id": instrument.instrument_id,
        "station_id": instrument.station_id,
        "manufacturer": instrument.manufacturer,
        "model": instrument.model,
        "serial_number": instrument.serial_number,
        "calibration_interval_days": instrument.calibration_interval_days,
        "last_calibrated_at": _utc(instrument.last_calibrated_at).isoformat() if instrument.last_calibrated_at else None,
        "next_calibration_due_at": due.isoformat() if due else None,
        "days_until_due": days_until_due,
        "calibration_status": status,
        "latest_calibration_result": last_record.result if last_record else None,
        "active": instrument.active,
        "notes": instrument.notes,
    }


@app.get("/api/instruments")
def list_instruments(db: Session = Depends(get_db)):
    rows = db.scalars(select(Instrument).order_by(Instrument.instrument_id)).all()
    return [_instrument_payload(item, db) for item in rows]


@app.post("/api/instruments", status_code=201)
def create_instrument(payload: InstrumentCreate, db: Session = Depends(get_db)):
    instrument_id = payload.instrument_id.strip().upper()
    existing = db.get(Instrument, instrument_id)
    if existing:
        raise HTTPException(status_code=409, detail=f"Instrument '{instrument_id}' is already registered.")
    instrument = Instrument(
        instrument_id=instrument_id,
        station_id=payload.station_id.strip().upper(),
        manufacturer=payload.manufacturer.strip() if payload.manufacturer else None,
        model=payload.model.strip() if payload.model else None,
        serial_number=payload.serial_number.strip() if payload.serial_number else None,
        calibration_interval_days=payload.calibration_interval_days,
        notes=payload.notes,
        active=True,
    )
    db.add(instrument)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The instrument serial number is already registered.") from exc
    db.refresh(instrument)
    return _instrument_payload(instrument, db)


@app.post("/api/instruments/{instrument_id}/calibrations", status_code=201)
def add_calibration_record(instrument_id: str, payload: CalibrationCreate, db: Session = Depends(get_db)):
    normalized_id = instrument_id.strip().upper()
    instrument = db.get(Instrument, normalized_id)
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument '{normalized_id}' is not registered.")
    calibrated_at = _utc(payload.calibrated_at)
    due_at = calibrated_at + timedelta(days=instrument.calibration_interval_days)
    record = CalibrationRecord(
        instrument_id=normalized_id, calibrated_at=calibrated_at, due_at=due_at,
        result=payload.result, performed_by=payload.performed_by.strip(),
        certificate_ref=payload.certificate_ref, notes=payload.notes,
    )
    db.add(record)
    instrument.last_calibrated_at = calibrated_at
    instrument.next_calibration_due_at = due_at
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not save calibration record.") from exc
    db.refresh(instrument)
    return {"record_id": record.id, "instrument": _instrument_payload(instrument, db), "result": record.result}


@app.post("/api/instruments/{instrument_id}/service-records", status_code=201)
def add_service_record(instrument_id: str, payload: ServiceRecordCreate, db: Session = Depends(get_db)):
    normalized_id = instrument_id.strip().upper()
    instrument = db.get(Instrument, normalized_id)
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument '{normalized_id}' is not registered.")
    record = ServiceRecord(
        instrument_id=normalized_id, event_date=_utc(payload.event_date),
        event_type=payload.event_type.strip(), status=payload.status.strip().lower(),
        description=payload.description.strip(), performed_by=payload.performed_by.strip(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {
        "record_id": record.id, "instrument_id": normalized_id,
        "event_date": _utc(record.event_date).isoformat(), "event_type": record.event_type,
        "status": record.status, "description": record.description, "performed_by": record.performed_by,
    }


@app.get("/api/instruments/{instrument_id}/history")
def instrument_history(instrument_id: str, db: Session = Depends(get_db)):
    normalized_id = instrument_id.strip().upper()
    instrument = db.get(Instrument, normalized_id)
    if not instrument:
        raise HTTPException(status_code=404, detail=f"Instrument '{normalized_id}' is not registered.")
    calibrations = db.scalars(
        select(CalibrationRecord).where(CalibrationRecord.instrument_id == normalized_id)
        .order_by(CalibrationRecord.calibrated_at.desc())
    ).all()
    services = db.scalars(
        select(ServiceRecord).where(ServiceRecord.instrument_id == normalized_id)
        .order_by(ServiceRecord.event_date.desc())
    ).all()
    return {
        "instrument": _instrument_payload(instrument, db),
        "calibration_records": [{
            "id": item.id, "calibrated_at": _utc(item.calibrated_at).isoformat(),
            "due_at": _utc(item.due_at).isoformat(), "result": item.result,
            "performed_by": item.performed_by, "certificate_ref": item.certificate_ref, "notes": item.notes,
        } for item in calibrations],
        "service_records": [{
            "id": item.id, "event_date": _utc(item.event_date).isoformat(),
            "event_type": item.event_type, "status": item.status,
            "description": item.description, "performed_by": item.performed_by,
        } for item in services],
    }


@app.get("/api/calibration/summary")
def calibration_summary(db: Session = Depends(get_db)):
    instruments = [_instrument_payload(item, db) for item in db.scalars(select(Instrument).order_by(Instrument.instrument_id)).all()]
    counts = {key: sum(1 for item in instruments if item["calibration_status"] == key) for key in ("current", "due_soon", "overdue", "uncalibrated", "calibration_failed")}
    return {
        "total_instruments": len(instruments),
        "current_count": counts["current"],
        "due_soon_count": counts["due_soon"],
        "overdue_count": counts["overdue"],
        "uncalibrated_count": counts["uncalibrated"],
        "calibration_failed_count": counts["calibration_failed"],
        "instruments": instruments,
        "data_notice": "Demo instrument registry and calibration records are synthetic. Replace them with verified records before operational use.",
    }
