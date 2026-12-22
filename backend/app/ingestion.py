from __future__ import annotations

import csv
import io
import json
import math
from datetime import datetime, timezone
from typing import Any


REQUIRED_COLUMNS = {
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
}
OPTIONAL_COLUMNS = {"batch_id"}
KNOWN_COLUMNS = REQUIRED_COLUMNS | OPTIONAL_COLUMNS


def parse_payload(filename: str, content: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse CSV or JSON records and report unexpected columns as schema drift."""
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    text = content.decode("utf-8-sig")

    if suffix == "csv":
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV file is empty or has no header row.")
        rows = list(reader)
        columns = {str(column).strip().lower() for column in reader.fieldnames if column}
    elif suffix == "json":
        payload = json.loads(text)
        if isinstance(payload, dict):
            payload = payload.get("measurements", payload.get("data", []))
        if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
            raise ValueError("JSON must contain an array of measurement objects (or a 'measurements' array).")
        rows = payload
        columns = {str(key).strip().lower() for row in rows for key in row.keys()}
    else:
        raise ValueError("Unsupported file type. Upload a .csv or .json file.")

    normalized_rows = []
    for row in rows:
        normalized_rows.append({str(key).strip().lower(): value for key, value in row.items() if key is not None})

    unexpected = sorted(columns - KNOWN_COLUMNS)
    warnings = [f"Unexpected column(s) detected: {', '.join(unexpected)}. These may indicate schema drift." ] if unexpected else []
    missing_columns = sorted(REQUIRED_COLUMNS - columns)
    if missing_columns:
        warnings.append(f"Required column(s) missing from file: {', '.join(missing_columns)}.")
    return normalized_rows, warnings


def _parse_timestamp(value: Any) -> datetime:
    if value is None or str(value).strip() == "":
        raise ValueError("timestamp is missing")
    parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _parse_float(value: Any, field: str) -> float:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{field} is missing")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def normalize_measurement(row: dict[str, Any], source_file: str) -> dict[str, Any]:
    """Validate one record and normalize its identifiers for consistent grouping."""
    missing = sorted(column for column in REQUIRED_COLUMNS if row.get(column) is None or str(row.get(column)).strip() == "")
    if missing:
        raise ValueError(f"missing required value(s): {', '.join(missing)}")

    station_id = str(row["station_id"]).strip().upper().replace(" ", "-")
    instrument_id = str(row["instrument_id"]).strip().upper().replace(" ", "-")
    operator_id = str(row["operator_id"]).strip().upper().replace(" ", "-")
    sample_id = str(row["sample_id"]).strip()
    metric_name = str(row["metric_name"]).strip().lower().replace(" ", "_")
    unit = str(row["unit"]).strip()

    lower = _parse_float(row["spec_lower"], "spec_lower")
    upper = _parse_float(row["spec_upper"], "spec_upper")
    measured = _parse_float(row["measured_value"], "measured_value")
    if lower >= upper:
        raise ValueError("spec_lower must be less than spec_upper")

    return {
        "measured_at": _parse_timestamp(row["timestamp"]),
        "station_id": station_id,
        "instrument_id": instrument_id,
        "operator_id": operator_id,
        "sample_id": sample_id,
        "metric_name": metric_name,
        "measured_value": measured,
        "unit": unit,
        "spec_lower": lower,
        "spec_upper": upper,
        "batch_id": str(row.get("batch_id", "")).strip() or None,
        "source_file": source_file,
    }
