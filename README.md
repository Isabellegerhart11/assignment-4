# Market Workstation — Assignment 4

## Status

Stages 1–2 are complete: the repository, documentation foundation, FastAPI backend foundation, and SQLite observation repository exist. The frontend, Yahoo Finance feed adapter, browser WebSocket endpoint, chart, and replay interface are not implemented yet.

## Part 4.1 goal

Build a local Vue and FastAPI dashboard that receives live Yahoo Finance market data, displays updating candlesticks and volume, persists observations in SQLite, and supports retrieval and replay. The dashboard must disclose its source, data age, and feed state.

## Planned architecture

```text
Yahoo Finance -> FastAPI feed adapter -> SQLite + WebSocket hub -> Vue dashboard
```

The detailed planned data flow, schema, design choices, and test strategy are in [`docs/`](docs/).

## Backend setup and startup

The backend requires Python 3.11 or later. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
../.venv/bin/uvicorn app.main:app --reload
```

The health endpoint is available at `http://127.0.0.1:8000/health`. On startup, the backend creates the local SQLite database at `data/market.db` unless `MARKET_DB_PATH` is set. The current CORS policy permits only the planned local frontend address, `http://localhost:5173`.

Run the backend tests from the repository root:

```bash
.venv/bin/pytest
```

No credentials are needed for the implemented foundation. Do not commit credentials; local secrets belong in an ignored `.env` file, with a safe `.env.example` added only if configuration becomes necessary.

## Documentation

- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing plan](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [AI-use disclosure](AI-USE.md)
- [Submission report](report.md)

## Current implementation

- FastAPI application factory with a typed `/health` endpoint.
- Local-only CORS configuration for the future Vue development server.
- Idempotent SQLite initialization for append-only market observations.
- Typed normalized observation models and repository rules for duplicates, revisions, and out-of-order retrieval.
- Automated backend tests for the health endpoint, CORS, database initialization, duplicate suppression, append-only revisions, and chronological retrieval.

## Scope

This application is for coursework and simulated observation/replay only. It does not provide trading advice or place trades.
