from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.database import Base, SessionLocal, engine
from app.operations_models import CalibrationRecord, Instrument, ServiceRecord
from app.models import Measurement, IngestionBatch  # register existing tables in metadata
from app.gauge_rr_models import GaugeRRMeasurement  # register existing Gauge R&R table
from app.operations_models import StationComparisonMeasurement  # register comparison table


DEMO_INSTRUMENTS = [
    ("INS-01", "OPT-01", "OptiMetrics (simulated)", "OM-200", "SIM-CAL-001", 180, 150),
    ("INS-02", "OPT-02", "OptiMetrics (simulated)", "OM-200", "SIM-CAL-002", 180, 35),
    ("INS-03", "OPT-03", "OptiMetrics (simulated)", "OM-200", "SIM-CAL-003", 180, 210),
]


def main() -> None:
    Base.metadata.create_all(bind=engine)
    today = datetime.now(timezone.utc)
    with SessionLocal() as db:
        created = 0
        for instrument_id, station_id, manufacturer, model, serial, interval_days, days_ago in DEMO_INSTRUMENTS:
            if db.get(Instrument, instrument_id):
                continue
            last_calibrated = today - timedelta(days=days_ago)
            due_at = last_calibrated + timedelta(days=interval_days)
            instrument = Instrument(
                instrument_id=instrument_id,
                station_id=station_id,
                manufacturer=manufacturer,
                model=model,
                serial_number=serial,
                calibration_interval_days=interval_days,
                last_calibrated_at=last_calibrated,
                next_calibration_due_at=due_at,
                active=True,
                notes="Synthetic training record; not a real instrument certificate.",
            )
            db.add(instrument)
            db.flush()
            db.add(CalibrationRecord(
                instrument_id=instrument_id,
                calibrated_at=last_calibrated,
                due_at=due_at,
                result="passed",
                performed_by="DEMO-CAL-TECH",
                certificate_ref=f"DEMO-CERT-{instrument_id}",
                notes="Synthetic initial calibration record.",
            ))
            db.add(ServiceRecord(
                instrument_id=instrument_id,
                event_date=last_calibrated - timedelta(days=14),
                event_type="preventive_maintenance",
                status="completed",
                description="Synthetic preventive inspection and cleaning.",
                performed_by="DEMO-SERVICE-TEAM",
            ))
            created += 1
        db.commit()
    print(f"Seeded {created} synthetic instruments (existing records were left unchanged).")


if __name__ == "__main__":
    main()
