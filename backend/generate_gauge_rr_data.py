from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


SEED = 20261222
PARTS = [f"PART-{index:02d}" for index in range(1, 11)]
OPERATORS = ["OP-GRR-01", "OP-GRR-02", "OP-GRR-03"]
OPERATOR_BIAS = {"OP-GRR-01": -0.035, "OP-GRR-02": 0.010, "OP-GRR-03": 0.025}
STUDY_ID = "GRR-DEMO-001"


def generate_rows() -> list[dict[str, str]]:
    rng = random.Random(SEED)
    start = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
    rows: list[dict[str, str]] = []
    for part_index, part_id in enumerate(PARTS):
        part_baseline = 49.25 + part_index * 0.145
        for operator_index, operator_id in enumerate(OPERATORS):
            interaction = ((part_index % 3) - 1) * (operator_index - 1) * 0.012
            for trial in (1, 2):
                timestamp = start + timedelta(minutes=len(rows) * 3)
                value = part_baseline + OPERATOR_BIAS[operator_id] + interaction + rng.gauss(0, 0.045)
                rows.append({
                    "study_id": STUDY_ID,
                    "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
                    "station_id": "GRR-01",
                    "instrument_id": "INS-GRR-01",
                    "operator_id": operator_id,
                    "part_id": part_id,
                    "trial": str(trial),
                    "metric_name": "optical_alignment",
                    "measured_value": f"{value:.5f}",
                    "unit": "um",
                    "spec_lower": "47.0",
                    "spec_upper": "53.0",
                })
    return rows


if __name__ == "__main__":
    output = Path(__file__).resolve().parents[1] / "data" / "gauge_rr_study.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = generate_rows()
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic crossed-study observations to {output}")
    print("Design: 10 parts x 3 operators x 2 trials = 60 measurements")
