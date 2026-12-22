# Case Study: OptiTrack — Optical Test Data Quality & Drift Monitoring

## Project summary

OptiTrack is a full-stack portfolio prototype for ingesting simulated optical measurement data, monitoring station behavior, evaluating measurement-system variation, and maintaining instrument calibration and service records.

**Stack:** Python, FastAPI, SQLAlchemy, PostgreSQL, Docker Compose, React, TypeScript, Vite, Recharts, PyTest.

**Data notice:** All supplied readings, study observations, instrument records, calibration certificates, and service events are synthetic. The project is not connected to physical instruments, Meta systems, or a production manufacturing environment.

## Problem framing

Measurement data from multiple test stations is only useful when its lineage, quality, and interpretation can be evaluated. A dashboard that displays averages alone can hide schema changes, invalid rows, station offsets, measurement-system variation, process instability, and overdue calibration.

The project addresses this as a unified software workflow: collect measurements, retain ingestion reports, calculate statistical diagnostics, associate alerts with underlying conditions, and preserve operator acknowledgement and instrument history.

## System design

The React/TypeScript frontend calls a FastAPI REST API. FastAPI uses SQLAlchemy models to persist measurement observations, ingestion batches, Gauge R&R study rows, paired station-comparison rows, instrument metadata, calibration records, service events, and alert acknowledgements in PostgreSQL.

The backend separates major concerns into ingestion/normalization, statistical analytics, Gauge R&R, station comparison, calibration operations, and data-quality/alert logic. The dashboard exposes Overview, Gauge R&R, Station Comparison, Calibration, and Data Quality & Alerts workspaces.

## Engineering workflows

### 1. Ingestion and data quality

CSV measurement uploads are parsed and normalized. Required metadata, timestamps, numeric values, and specification limits are validated. Ingestion batch metadata retains row counts, warnings, and rejected-row details. Additional checks identify unexpected columns, missing schema fields, duplicate observation identities, non-finite readings, and out-of-spec results.

### 2. Process monitoring

Sequential individual readings are analyzed with Individuals and Moving Range (I-MR) charts. The platform reports center lines, three-sigma control limits, and the number of points/ranges outside limits. It also calculates Cp/Cpk and Pp/Ppk, with explicit cautions that capability indices require stable-process and distribution assumptions.

The current drift implementation is an exploratory linear-trend heuristic based on slope and early/late window shift thresholds. It is not presented as a validated change-point detector or causal diagnosis.

### 3. Measurement System Analysis

A dedicated balanced crossed Gauge R&R demonstration uses 10 parts, 3 operators, and 2 trials per part/operator (60 observations). A two-way random-effects ANOVA approach separates repeatability, operator/reproducibility, part-to-part, and total Gauge R&R variation. The API returns variance components, percentage contribution, percentage study variation, percentage tolerance, NDC, operator means, part means, and ANOVA summaries.

### 4. Station comparison

A separate paired dataset contains 60 shared samples across three simulated stations (180 measurements). Paired identities allow the comparison service to calculate Pearson correlation, regression, mean bias, MAE, RMSE, and Bland–Altman limits of agreement. Correlation is treated as association, not proof that two stations are interchangeable.

### 5. Instrument operations and alerts

The instrument registry records station association and calibration intervals. Calibration records retain result, performer, certificate reference, and due-date calculations. Service records are available through per-instrument history. A rule-based alert engine identifies data-quality, out-of-spec, control-chart, drift, and calibration conditions. Acknowledgements are persisted and remain visible after subsequent requests and browser refreshes.

## Demonstration results

The following figures are observations from the bundled synthetic datasets and local demonstration runs; they are not measurements from real equipment.

- **Measurement dataset:** 360 observations across 3 simulated stations; 9/360 readings (2.5%) outside the configured specification limits.
- **OPT-03 drift scenario:** the exploratory detector reported an increasing trend of approximately 1.638 µm/hour and an early-to-late mean shift of approximately +2.668 µm. Its I-chart reported 23 individual signals and the MR chart reported 2 signals in the recorded demo run.
- **OPT-01 comparison:** the drift detector did not cross its configured thresholds; the I-chart reported 1 individual signal and the MR chart reported 0 signals in the recorded demo run. This illustrates that absence of a linear drift alert does not imply complete statistical control.
- **Gauge R&R study:** 60 observations from 10 parts, 3 operators, and 2 trials; approximately 11.29% Gauge R&R study variation, 4.94% of tolerance, 1.27% variance contribution, and 12 distinct categories.
- **Station comparison:** 60 paired samples for OPT-01 vs. OPT-02; Pearson correlation approximately 0.9923, mean bias approximately +0.0755 µm, MAE approximately 0.0755 µm, and RMSE approximately 0.0790 µm. The demo Bland–Altman limits were approximately +0.0294 to +0.1216 µm.

## Verification

The repository's existing backend unit suite was locally observed with 26 passing tests. The frontend TypeScript/Vite production build completed successfully after adding lazy loading for secondary dashboard workspaces. The main JavaScript bundle decreased from approximately 662 KB to 572 KB (uncompressed), with separate chunks emitted for Gauge R&R, Station Comparison, Calibration, and Data Quality & Alerts.

Three HTTP-level API integration tests are supplied separately in `backend/tests/test_api_integration.py`. Run the full test suite locally and record the actual result before claiming the expanded test count.

## Key engineering decisions

- Use I-MR charts for individual sequential readings; do not invent rational subgroups for X-bar/R charts.
- Keep Gauge R&R and station agreement as separate designed studies rather than treating unrelated production-like rows as paired or repeated observations.
- Report correlation and agreement statistics together because high correlation alone does not establish interchangeability.
- Retain ingestion batch warnings and rejected-row details instead of silently dropping problematic input.
- Keep alert generation rule-based and acknowledgements persistent; do not describe the current system as an AI agent.
- Use synthetic records and explicit limitations so the prototype does not imply real manufacturing qualification.

## Current limitations and future work

The bundled data and thresholds are synthetic demonstration inputs. The drift detector is heuristic and has not been validated against reference change-point datasets. The Gauge R&R implementation needs validation against independently reviewed reference calculations before any real measurement-system decision. The integration tests use SQLite for isolation; PostgreSQL dialect-specific behavior and browser-level E2E flows are not covered by these tests. Authentication, authorization, deployment hardening, and observability for an externally exposed system remain future work.

## Takeaway

OptiTrack demonstrates the engineering path from raw measurement ingestion to validated records, statistical diagnostics, operational alerts, calibration traceability, and a user-facing analytics product. Its strongest portfolio value is the combination of full-stack implementation with explicit statistical assumptions, testable workflows, and responsible treatment of synthetic data.
