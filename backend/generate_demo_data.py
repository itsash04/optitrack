from __future__ import annotations

import csv
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "demo_measurements.csv"


def main() -> None:
    random.seed(42)
    start = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)
    columns = [
        "timestamp", "station_id", "instrument_id", "operator_id", "sample_id",
        "metric_name", "measured_value", "unit", "spec_lower", "spec_upper", "batch_id",
    ]
    rows = []

    station_config = {
        "OPT-01": ("INS-01", "OP-01", 49.95),
        "OPT-02": ("INS-02", "OP-02", 50.12),
        "OPT-03": ("INS-03", "OP-03", 50.00),
    }

    for station_index, (station, (instrument, operator, baseline)) in enumerate(station_config.items()):
        for sample_index in range(120):
            # OPT-03 contains an intentionally simulated gradual upward drift.
            drift = 0.025 * sample_index if station == "OPT-03" else 0.0
            noise = random.gauss(0, 0.36)
            value = baseline + drift + noise

            # A few synthetic spikes make out-of-spec monitoring testable.
            if station == "OPT-03" and sample_index in {112, 117, 119}:
                value += 1.5

            rows.append({
                "timestamp": (start + timedelta(minutes=sample_index)).isoformat().replace("+00:00", "Z"),
                "station_id": station,
                "instrument_id": instrument,
                "operator_id": operator,
                "sample_id": f"S{station_index + 1:02d}-{sample_index + 1:04d}",
                "metric_name": "optical_alignment",
                "measured_value": f"{value:.4f}",
                "unit": "um",
                "spec_lower": "47.0",
                "spec_upper": "53.0",
                "batch_id": f"BATCH-{1 + sample_index // 30:02d}",
            })

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic measurements to {OUTPUT}")
    print("Notice: values are simulated for portfolio demonstration, not real instrument data.")


if __name__ == "__main__":
    main()
