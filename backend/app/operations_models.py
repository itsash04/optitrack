from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class StationComparisonMeasurement(Base):
    """Paired, synthetic station-comparison observations for the same sample."""

    __tablename__ = "station_comparison_measurements"
    __table_args__ = (
        UniqueConstraint(
            "study_id", "sample_id", "station_id", "metric_name",
            name="uq_station_comparison_study_sample_station_metric",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    study_id: Mapped[str] = mapped_column(String(100), index=True)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    station_id: Mapped[str] = mapped_column(String(80), index=True)
    instrument_id: Mapped[str] = mapped_column(String(80), index=True)
    sample_id: Mapped[str] = mapped_column(String(100), index=True)
    metric_name: Mapped[str] = mapped_column(String(100), index=True)
    measured_value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30))
    spec_lower: Mapped[float] = mapped_column(Float)
    spec_upper: Mapped[float] = mapped_column(Float)


class Instrument(Base):
    """Instrument registry with the latest known calibration schedule."""

    __tablename__ = "instruments"

    instrument_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    station_id: Mapped[str] = mapped_column(String(80), index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    calibration_interval_days: Mapped[int] = mapped_column(Integer, default=180)
    last_calibrated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_calibration_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CalibrationRecord(Base):
    __tablename__ = "calibration_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.instrument_id"), index=True)
    calibrated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    result: Mapped[str] = mapped_column(String(20))
    performed_by: Mapped[str] = mapped_column(String(120))
    certificate_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ServiceRecord(Base):
    __tablename__ = "service_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey("instruments.instrument_id"), index=True)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_type: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(40), default="completed")
    description: Mapped[str] = mapped_column(String(1000))
    performed_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AlertAcknowledgement(Base):
    """Operator acknowledgement for a currently generated alert fingerprint."""

    __tablename__ = "alert_acknowledgements"

    alert_key: Mapped[str] = mapped_column(String(240), primary_key=True)
    acknowledged_by: Mapped[str] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
