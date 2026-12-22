# Data Quality & Alerts — Design Notes

## Data quality summary

`GET /api/data-quality/summary` returns aggregate checks computed from the measurement store and ingestion-batch audit records.

| Check | Rule |
|---|---|
| Required metadata completeness | Station, instrument, operator, sample, metric, and unit must be populated. |
| Schema consistency | Unexpected input columns are schema-drift warnings; missing required columns are critical. |
| Duplicate observations | Same station, instrument, sample, metric, and timestamp identity. |
| Numeric/specification validity | Measurements must be finite; lower specification limit must be below upper specification limit. |
| Specification compliance | Measurement outside its row's lower/upper engineering specification limits. |
| Ingestion row validation | Rows rejected by row-level parser/normalization validation. |

Duplicate identities are reported; no row is automatically removed. `completeness_rate` measures required text-metadata completeness, not overall process capability.

## Alert rules

`GET /api/alerts` computes alerts at request time from current local records:

- `data_quality`: unexpected/missing schema columns, invalid rows, duplicate identities, incomplete metadata, invalid specification definitions, non-finite values.
- `process_quality`: measurements outside specification, grouped by station and metric.
- `process_monitoring`: I-chart/MR-chart signals and the existing exploratory drift heuristic, grouped by station and metric.
- `calibration`: due soon, overdue, uncalibrated, and latest calibration failed.

Severity is `critical`, `warning`, or `info`. Alert keys are stable fingerprints of the associated batch, measurement group, station/metric, or instrument/status.

## Acknowledgements

`POST /api/alerts/{alert_key}/acknowledge` stores the alert key, operator ID, optional note, and acknowledgement timestamp in `alert_acknowledgements`. Acknowledging an alert does not remove it or clear its cause. The alert engine re-evaluates conditions on every request. If a condition is no longer present, the active alert disappears from the current list; its acknowledgement record remains in the database.

## Operational caveats

- This is a local portfolio demonstration, not a validated production quality-management system.
- The drift detector remains an exploratory linear-trend heuristic.
- Control limits and alerts should be interpreted with domain context and validated thresholds.
- Calibration data and certificates in this project are synthetic examples only.
