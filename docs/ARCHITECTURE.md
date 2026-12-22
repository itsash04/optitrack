# OptiTrack — System Architecture

## 1. Overview

OptiTrack is a full-stack engineering measurement intelligence
platform for monitoring optical measurement systems, analyzing
manufacturing measurement quality, and tracking instrument
calibration and maintenance.

The application uses a React and TypeScript frontend, a Python
FastAPI backend, SQLAlchemy persistence, and PostgreSQL.

All bundled measurement datasets and instrument records are
synthetic demonstration data.

## 2. Architecture

```mermaid
flowchart TB
    User[Engineer / Quality Analyst]

    subgraph Frontend["Frontend — React + TypeScript"]
        Overview[Measurement Overview]
        GRR[Gauge R&R]
        Station[Station Comparison]
        Calibration[Calibration Management]
        Quality[Data Quality & Alerts]
        APIClient[API Client]
    end

    subgraph Backend["Backend — Python + FastAPI"]
        Routes[REST API Routes]
        Ingestion[Data Ingestion & Validation]
        Analytics[Statistical Analytics]
        GRRService[Gauge R&R / ANOVA]
        Comparison[Station Correlation & Agreement]
        Instrument[Calibration & Service Management]
        AlertEngine[Rule-Based Alert Engine]
    end

    ORM[SQLAlchemy ORM]
    DB[(PostgreSQL)]

    User --> Frontend
    Overview --> APIClient
    GRR --> APIClient
    Station --> APIClient
    Calibration --> APIClient
    Quality --> APIClient

    APIClient --> Routes
    Routes --> Ingestion
    Routes --> Analytics
    Routes --> GRRService
    Routes --> Comparison
    Routes --> Instrument
    Routes --> AlertEngine

    Ingestion --> ORM
    Analytics --> ORM
    GRRService --> ORM
    Comparison --> ORM
    Instrument --> ORM
    AlertEngine --> ORM

    ORM --> DB
