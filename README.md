# OptiTrack — Optical Test Data Quality & Drift Monitoring Platform

OptiTrack is a full-stack engineering analytics portfolio project for ingesting simulated optical measurement data, monitoring measurement quality, comparing test stations, analyzing measurement-system variation, and tracking instrument calibration and service activity.

The project combines a **FastAPI + PostgreSQL backend** with a **React + TypeScript analytics dashboard**. It demonstrates data engineering, statistical process monitoring, measurement-system analysis, explainable operational alerts, and full-stack application development.

> **Data and scope notice:** All measurement datasets, station comparisons, Gauge R&R studies, instrument records, calibration certificates, and service events included with this repository are synthetic demonstration data. OptiTrack is a portfolio prototype; it is not connected to real optical instruments, Meta systems, or production manufacturing equipment, and its outputs must not be used to qualify real measurement systems or make production decisions.

## Highlights

### Measurement data ingestion and quality

- Ingest measurement records through the FastAPI service from CSV uploads.
- Store measurement records and ingestion-batch metadata in PostgreSQL.
- Validate required fields, numeric values, metadata completeness, and specification limits.
- Report unexpected columns as schema-drift warnings and distinguish them from missing required columns.
- Identify duplicate observation identities within an upload.
- Track rejected/skipped rows, validation issues, and out-of-spec measurements.

### Statistical process monitoring

- Generate Individuals and Moving Range (I-MR) control-chart statistics for sequential individual measurements.
- Calculate control-chart center lines and control limits, and count observations/ranges outside those limits.
- Calculate process capability and performance indices: **Cp, Cpk, Pp, and Ppk**.
- Estimate linear measurement drift and compare slope and early/late window shifts with configurable thresholds.
- Compare station measurements using paired sample identities.
- Calculate Pearson correlation, regression, mean bias, MAE, RMSE, and Bland–Altman limits of agreement.

### Measurement System Analysis (Gauge R&R)

- Analyze a balanced crossed study using a two-way random-effects ANOVA method.
- Separate repeatability, operator/reproducibility, part-to-part, and total Gauge R&R variation.
- Report variance components, percentage contribution, percentage study variation, percentage tolerance, and number of distinct categories (NDC).
- Display operator means, part means, variance components, and ANOVA summaries in the dashboard.

### Instrument calibration and service tracking

- Maintain an instrument registry and associate instruments with stations.
- Record calibration dates, intervals, results, performers, and certificate references.
- Calculate next-due dates and identify current, due-soon, overdue, failed, and uncalibrated states.
- Record maintenance/service events and retain a per-instrument history.

### Rule-based alerts

- Generate alerts from data-quality findings, out-of-spec readings, control-chart signals, and detected drift.
- Generate calibration alerts for due-soon, overdue, failed, and uncalibrated instruments.
- Acknowledge alerts with an operator identifier and optional note.
- Persist acknowledgement records so acknowledgement state survives browser refreshes.

## Architecture

```mermaid
flowchart LR
    U[User] --> FE[React + TypeScript Dashboard]
    FE -->|HTTP / JSON| API[FastAPI REST API]
    API --> ORM[SQLAlchemy Models]
    ORM --> DB[(PostgreSQL)]
    API --> ING[Ingestion & Validation]
    API --> ANA[Analytics Engine]
    ANA --> SPC[I-MR / Cp / Cpk / Drift]
    ANA --> GRR[Gauge R&R / ANOVA]
    ANA --> STA[Station Correlation / Agreement]
    API --> OPS[Calibration / Service / Alerts]
    DATA[Synthetic CSV Study Data] -->|Upload| ING
```

### Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy, Pydantic, Uvicorn |
| Database | PostgreSQL 16, Docker Compose |
| Analytics | Python, NumPy/Pandas and statistical routines implemented in the backend |
| Frontend | React, TypeScript, Vite |
| Visualization | Recharts |
| Testing | Pytest, TypeScript compiler, Vite production build |
| API exploration | FastAPI / Swagger UI (`/docs`) |

## Repository layout

```text
optitrack/
├── backend/
│   ├── app/                 # API routes, models, ingestion and analytics logic
│   ├── tests/               # Backend automated tests
│   ├── generate_demo_data.py
│   ├── generate_gauge_rr_data.py
│   ├── generate_station_comparison_data.py
│   ├── seed_demo_instruments.py
│   └── requirements.txt
├── data/                    # Synthetic demonstration CSV datasets
├── docs/                    # Feature and methodology documentation
├── frontend/
│   ├── src/                 # React pages, API client and styles
│   ├── package.json
│   └── vite.config.ts
├── docker-compose.yml
├── .env.example
└── README.md
```

## Requirements

- macOS, Linux, or Windows with a compatible shell
- Python **3.11 or later**
- Node.js and npm
- Docker Desktop (or Docker Engine with the Compose plugin)
- Git

The project uses Python 3.11+ syntax. Create the virtual environment with a Python 3.11+ interpreter; a Python 3.9 environment will not work.

## Local setup

Run commands from the repository root unless stated otherwise.

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd optitrack
```

### 2. Configure the backend environment

```bash
cp .env.example .env
```

The example `DATABASE_URL` is configured for the local PostgreSQL container exposed on host port `5433`. The credentials in the example and Compose file are **local-development-only demo credentials**. Change them before using the project in any shared or externally reachable environment. Never commit your actual `.env` file.

### 3. Start PostgreSQL

```bash
docker compose up -d db
docker compose ps
```

Wait until the `db` service reports a healthy state. The container listens on PostgreSQL port `5432`; Docker maps it to `localhost:5433` on the host.

### 4. Create the Python environment and install dependencies

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
```

If your machine uses a different Python 3.11+ executable name, substitute that executable when creating the virtual environment.

### 5. Start the backend

```bash
cd backend
uvicorn app.main:app --reload
```

Backend URLs:

- API base URL: <http://127.0.0.1:8000>
- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

Keep this terminal running. Open a second terminal for the frontend and/or tests.

### 6. Configure and start the frontend

From the repository root in a second terminal:

```bash
cp frontend/.env.example frontend/.env
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

To create and verify a production build:

```bash
npm run build
```

The build may report a bundle-size advisory from Vite. A successful build still exits successfully; code-splitting can be improved as a future optimization.

## Running tests

### Backend

From the repository root:

```bash
source .venv/bin/activate
cd backend
python -m pytest -q
```

The project was locally verified with **26 passing backend tests** at the time this README was prepared. Re-run the test suite after making changes; test counts may change as coverage grows.

### Frontend

From the repository root:

```bash
cd frontend
npm run build
```

The local production build was verified successfully after correcting a Recharts tooltip callback type mismatch. The build emitted a non-blocking advisory that the minified JavaScript bundle exceeded Vite's default 500 kB warning threshold.

## Demonstration datasets

The `data/` directory contains synthetic CSVs for the main measurement workflow and the dedicated measurement-system/station-comparison studies.

| Dataset | Demonstration design |
|---|---|
| `demo_measurements.csv` | 360 measurement rows across three simulated stations (120 per station) |
| `gauge_rr_study.csv` | Crossed Gauge R&R: 10 parts × 3 operators × 2 trials = 60 observations |
| `station_comparison_demo.csv` | Paired station-comparison observations: 60 shared samples across three stations (180 readings) |

To regenerate the demonstration data, use the scripts in `backend/` as appropriate. Review each script before running it; generated CSVs may overwrite the corresponding demonstration files.

### Uploading demonstration data

Start the backend and open <http://127.0.0.1:8000/docs>. The Swagger interface lists the available endpoints and request schemas for measurement ingestion, Gauge R&R studies, station-comparison studies, and operational records.

The main measurement ingestion endpoint is:

```text
POST /api/measurements/ingest
```

Example upload from the repository root:

```bash
curl -X POST "http://127.0.0.1:8000/api/measurements/ingest" \
  -F "file=@data/demo_measurements.csv"
```

The Gauge R&R study upload endpoint is:

```text
POST /api/gauge-rr/studies/ingest
```

The station-comparison study upload endpoint is:

```text
POST /api/station-comparison/studies/ingest
```

Use the Swagger UI for the exact parameters and response schemas of the analysis, calibration, service-history, data-quality, and alert endpoints. Do not repeatedly upload the same demonstration study if the API identifies the study as already existing.

## Main API areas

The interactive API schema at `/docs` is the source of truth for the current endpoint list and parameter definitions. The application includes these API areas:

| API area | Representative endpoints / capability |
|---|---|
| Health | `GET /api/health` |
| Measurement ingestion | `POST /api/measurements/ingest` |
| Measurements and stations | `GET /api/measurements`, `GET /api/stations`, `GET /api/summary`, `GET /api/ingestion-batches` |
| Statistical analytics | `GET /api/analytics/control-chart`, `GET /api/analytics/process-capability`, `GET /api/analytics/drift` |
| Gauge R&R | `POST /api/gauge-rr/studies/ingest`, `GET /api/analytics/gauge-rr` |
| Station comparison | `POST /api/station-comparison/studies/ingest`, plus paired-station analysis endpoints |
| Data quality | `GET /api/data-quality/summary` |
| Alerts | `GET /api/alerts`, `POST /api/alerts/{alert_key}/acknowledge` |
| Calibration and service | Instrument registry, calibration records, service events, and history endpoints |

## Statistical methods and interpretation

### I-MR control charts

The main demonstration dataset contains individual sequential readings rather than pre-defined rational subgroups. For that reason, the project uses **Individuals and Moving Range (I-MR)** charts. X-bar/R charts would require a properly designed subgroup structure and are not inferred from these individual readings.

Control limits are estimates of process behavior; they are not engineering specification limits. A point outside a control limit is a statistical signal that warrants investigation, not proof of a specific physical cause.

### Process capability

The application reports Cp/Cpk (within-process estimates) and Pp/Ppk (overall performance estimates). Capability indices should be interpreted cautiously when the process is unstable, non-normal, or inadequately sampled. In particular, Cp/Cpk should not be treated as evidence of sustained capability when control-chart signals indicate instability.

### Drift detection

The current drift detector is an exploratory linear-trend heuristic using slope and early/late window-shift thresholds. It is not a validated industrial change-point detector or a causal diagnosis. Thresholds are demonstration settings and should be calibrated to the actual measurement process before operational use.

### Station comparison

Correlation measures association, not interchangeability. Station comparison therefore includes bias/error measures and Bland–Altman limits of agreement in addition to Pearson correlation. The demonstration relies on paired records sharing sample identities; comparing unrelated sample sets would not provide a meaningful agreement analysis.

### Gauge R&R

The demo Gauge R&R study uses a balanced crossed design and a two-way random-effects ANOVA approach. Negative method-of-moments variance-component estimates are truncated to zero in the current implementation. The resulting percentages and NDC are demonstration statistics, not an instrument qualification decision. Real studies require an appropriate sampling plan, representative parts/operators/trials, validated assumptions, and acceptance criteria agreed with the process owner.

## Illustrative synthetic results

The following values describe the included demonstration datasets and are provided to help verify the application. They are not real instrument or manufacturing results.

- Main measurement dataset: 360 records across three stations; 9 of 360 readings (2.5%) were outside the configured specification limits.
- OPT-03: the generated data contains an upward trend; the exploratory drift endpoint flagged it, and the I-MR analysis reported multiple control-chart signals.
- OPT-01: the generated data showed no drift under the configured linear-trend thresholds, while its I-chart reported one individual signal. This illustrates that absence of a linear drift alert does not imply complete statistical control.
- Gauge R&R demo: 60 observations, 10 parts, 3 operators, 2 trials; total Gauge R&R was approximately 11.29% of study variation, 4.94% of tolerance, and 1.27% of variance contribution, with 12 distinct categories.
- Station comparison: the paired synthetic study produces high correlation with a small non-zero mean bias. Interpret correlation and agreement statistics together.

## Current limitations and responsible use

- All supplied observations and operational records are synthetic.
- No physical optical instrument, calibration service, manufacturing execution system, or Meta infrastructure is connected.
- Alerts are rule-based. They do not constitute an AI agent, automatically service instruments, modify measurement data, or control equipment.
- Drift detection is a simple exploratory heuristic; no validated change-point algorithm or statistical backtesting framework is claimed.
- The demo calibration records and certificate references are fictional and must not be represented as real certifications.
- Authentication, authorization, and production deployment hardening should be added before exposing the API or dashboard beyond a trusted local development environment.
- Process specifications and alert thresholds are demonstration values. They must be reviewed and configured for a real use case.
## Roadmap

- [x] Multi-station measurement ingestion and PostgreSQL persistence
- [x] Data validation and ingestion audit information
- [x] I-MR control charts, capability indices, and exploratory drift detection
- [x] Crossed Gauge R&R / ANOVA demonstration
- [x] Paired station correlation and agreement analysis
- [x] Instrument registry, calibration records, and service history
- [x] Rule-based data-quality and operational alerts with persistent acknowledgement
- [ ] Expand integration and edge-case test coverage across PostgreSQL and the browser
- [ ] Improve frontend code splitting and bundle size
- [ ] Add authentication, role-based access, and production deployment configuration
- [ ] Validate analytics against independently reviewed reference datasets and documented acceptance criteria

## Contributing and reuse

This repository is a portfolio project. Before accepting external contributions or granting reuse rights, add a license file that reflects the author's intended terms. Do not assume that public visibility alone grants permission to reuse the code or datasets.

---

**Author:** Aishwaryaa Shree Muralitharan
**Project:** OptiTrack — Optical Test Data Quality & Drift Monitoring Platform

---

## Dashboard Screenshots

OptiTrack includes five connected workspaces for engineering
measurement intelligence. All displayed measurements and
instrument records in this demonstration are synthetic.

### 1. Measurement Overview

![OptiTrack Overview](assets/screenshots/01-overview.png)

### 2. Gauge R&R — Measurement System Analysis

![Gauge R&R](assets/screenshots/02-gauge-rr.png)

### 3. Station Correlation and Agreement

![Station Comparison](assets/screenshots/03-station-comparison.png)

### 4. Instrument Calibration Management

![Calibration Management](assets/screenshots/04-calibration.png)

### 5. Data Quality and Intelligent Alerts

![Data Quality and Alerts](assets/screenshots/05-data-quality-alerts.png)
## Engineering quality and case study

- [System architecture](docs/ARCHITECTURE.md)
- [Data quality and alert behavior](docs/DATA_QUALITY_AND_ALERTS.md)
- [API integration testing](docs/INTEGRATION_TESTING.md)
- [Technical case study and synthetic demonstration results](docs/CASE_STUDY.md)

The repository includes automated backend unit/API tests and a frontend production build check. GitHub Actions runs both checks on pushes and pull requests to `main`.
