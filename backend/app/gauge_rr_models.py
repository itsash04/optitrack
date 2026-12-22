from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class GaugeRRMeasurement(Base):
    """A repeated, crossed measurement-system study observation."""

    __tablename__ = "gauge_rr_measurements"
    __table_args__ = (
        UniqueConstraint(
            "study_id", "part_id", "operator_id", "trial",
            name="uq_gauge_rr_study_part_operator_trial",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    study_id: Mapped[str] = mapped_column(String(100), index=True)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    station_id: Mapped[str] = mapped_column(String(80), index=True)
    instrument_id: Mapped[str] = mapped_column(String(80), index=True)
    operator_id: Mapped[str] = mapped_column(String(80), index=True)
    part_id: Mapped[str] = mapped_column(String(100), index=True)
    trial: Mapped[int] = mapped_column(Integer)
    metric_name: Mapped[str] = mapped_column(String(100), index=True)
    measured_value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30))
    spec_lower: Mapped[float] = mapped_column(Float)
    spec_upper: Mapped[float] = mapped_column(Float)
