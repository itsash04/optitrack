from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field


class InstrumentCreate(BaseModel):
    instrument_id: str = Field(min_length=1, max_length=80)
    station_id: str = Field(min_length=1, max_length=80)
    manufacturer: str | None = Field(default=None, max_length=120)
    model: str | None = Field(default=None, max_length=120)
    serial_number: str | None = Field(default=None, max_length=120)
    calibration_interval_days: int = Field(default=180, ge=1, le=3650)
    notes: str | None = Field(default=None, max_length=1000)


class CalibrationCreate(BaseModel):
    calibrated_at: datetime
    result: str = Field(pattern="^(passed|failed)$")
    performed_by: str = Field(min_length=1, max_length=120)
    certificate_ref: str | None = Field(default=None, max_length=255)
    notes: str | None = Field(default=None, max_length=1000)


class ServiceRecordCreate(BaseModel):
    event_date: datetime
    event_type: str = Field(min_length=2, max_length=80)
    status: str = Field(default="completed", min_length=2, max_length=40)
    description: str = Field(min_length=3, max_length=1000)
    performed_by: str = Field(min_length=1, max_length=120)


class AlertAcknowledge(BaseModel):
    acknowledged_by: str = Field(min_length=1, max_length=120)
    note: str | None = Field(default=None, max_length=500)
