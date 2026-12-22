# OptiTrack API Integration Testing

## Purpose

The integration tests exercise HTTP routes through FastAPI's `TestClient` and verify that API operations persist and flow into downstream analytics, quality findings, alerts, and instrument history.

## Isolation and safety

`backend/tests/conftest.py` sets `DATABASE_URL=sqlite://` before application modules are imported. Each integration test then creates its own in-memory SQLite database using `StaticPool` and overrides FastAPI's `get_db` dependency. The test fixture drops its tables and disposes the engine at teardown.

These tests do not connect to or modify the developer's PostgreSQL database or bundled CSV data. The local PostgreSQL instance is still used for manual development and browser verification.

## Workflows covered

1. **Measurement-to-alert workflow** — upload 60 deterministic in-spec measurements with a known increasing trend; retrieve the stored rows; calculate I-MR and drift analytics; generate the corresponding alerts; acknowledge the drift alert; and verify the acknowledgement is reflected on a subsequent API request.
2. **Data-quality workflow** — upload a CSV containing an unexpected column and one invalid numeric value; verify the accepted/skipped row counts; retrieve the quality summary; and confirm schema-drift and invalid-row alerts are generated.
3. **Instrument lifecycle workflow** — register a synthetic instrument; record a passing calibration; add a service event; retrieve the instrument history; and verify the calibration summary.

## Run locally

From the repository root:

```bash
source .venv/bin/activate
cd backend
python -m pytest -q
```

The suite should include the existing unit tests plus three API integration tests. The expected total at the time these tests are added is 29 tests; use the actual pytest result as the source of truth.

## Scope and limitations

These are API integration tests using an isolated SQLite database, not a test against a live PostgreSQL container or browser automation. They validate route wiring, request/response behavior, SQLAlchemy persistence within the test database, and downstream business logic. A separate PostgreSQL-backed CI job and browser-level tests can be added if the project needs stronger database-dialect or UI coverage.
