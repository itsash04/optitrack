from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "station_comparison_demo.csv"
STUDY_ID = "STATION-COMP-DEMO-001"
STATIONS = {
    "OPT-01": "INS-01",
    "OPT-02": "INS-02",
    "OPT-03": "INS-03",
}
START = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        fields = ["study_id", "timestamp", "station_id", "instrument_id", "sample_id", "metric_name", "measured_value", "unit", "spec_lower", "spec_upper"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for i in range(60):
            sample_id = f"PAIR-{i + 1:03d}"
            latent = 49.65 + 0.008 * i + 0.19 * math.sin(i * 0.31) + 0.07 * math.cos(i * 0.13)
            common_noise = 0.018 * math.sin(i * 1.17)
            station_values = {
                "OPT-01": latent + common_noise,
                "OPT-02": latent + 0.075 + 0.024 * math.cos(i * 0.47) - common_noise * 0.35,
                "OPT-03": latent + 0.19 + 0.0025 * i + 0.035 * math.sin(i * 0.73) + common_noise * 0.5,
            }
            for station_id, instrument_id in STATIONS.items():
                writer.writerow({
                    "study_id": STUDY_ID,
                    "timestamp": (START + timedelta(minutes=i * 3)).isoformat().replace("+00:00", "Z"),
                    "station_id": station_id,
                    "instrument_id": instrument_id,
                    "sample_id": sample_id,
                    "metric_name": "optical_alignment",
                    "measured_value": f"{station_values[station_id]:.6f}",
                    "unit": "um",
                    "spec_lower": "47.0",
                    "spec_upper": "53.0",
                })
    print(f"Wrote 180 paired station observations to {OUTPUT}")
    print(f"Study: {STUDY_ID}; {len(STATIONS)} stations x 60 shared samples")
    print("All values are synthetic demonstration data.")


if __name__ == "__main__":
    main()
