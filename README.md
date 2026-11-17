# Market Workstation — Assignment 4

## Status

Stages 1–3 are complete: the repository, documentation foundation, FastAPI/SQLite backend, Yahoo Finance ingestion pipeline, retrieval API, deterministic tests, and a bounded live smoke test exist. The Vue frontend, browser WebSocket endpoint, chart, historical seed, and replay interface are still pending.

## Part 4.1 goal

Build a local Vue and FastAPI dashboard that receives live Yahoo Finance market data, displays updating candlesticks and volume, persists observations in SQLite, and supports retrieval and replay. The dashboard must disclose its source, data age, and feed state.

## Current architecture

```text
Yahoo Finance AsyncWebSocket
        |
        v
normalizer -> one-minute candle builder -> append-only SQLite
                                             |
                                             v
                              GET /api/observations/{symbol}

Future: SQLite + feed status -> FastAPI browser WebSocket -> Vue dashboard/chart
```

The detailed data flow, schema, design choices, and test strategy are in [`docs/`](docs/).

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
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
```

The implemented retrieval endpoint returns all stored versions in chronological candle/revision order:

```text
GET /api/observations/AAPL?source=yahoo-finance&interval_seconds=60
```

## Limited live smoke test

The live source is deliberately not an automated-test dependency. With the backend dependencies installed, run one short manual smoke test from the repository root. It ends after two persisted events or 20 seconds:

```bash
# First run: .venv/bin/python -m certifi
# Copy that printed CA-bundle path into SSL_CERT_FILE below if your Python setup needs it.
SSL_CERT_FILE=/path/to/certifi/cacert.pem PYTHONPATH=backend \
  .venv/bin/python backend/scripts/live_smoke.py --symbol AAPL --seconds 20 --event-limit 2
```

The command uses normal TLS certificate verification and writes only to the ignored local SQLite database. Do not disable TLS verification. On 2026-11-17, it received and stored two AAPL messages. See [`docs/evidence-log.md`](docs/evidence-log.md) for the observed field names and limitation.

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

- FastAPI application factory with typed `/health` and chronological observation-retrieval endpoints.
- Local-only CORS configuration for the future Vue development server.
- Idempotent SQLite initialization for append-only market observations.
- `yfinance.AsyncWebSocket` adapter for the approved `AAPL` source, with `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` states.
- Typed Yahoo-message normalization, including source time, local receipt time, source identifier when available, and compact raw payload JSON.
- One-minute candle building: active candles are provisional and a later interval finalizes them through an append-only revision. Out-of-order corrections create a new final revision.
- Automated backend tests for the health endpoint, CORS, database initialization, duplicate suppression, revisions, out-of-order corrections, feed-state transitions, and chronological retrieval.

## Scope

This application is for coursework and simulated observation/replay only. It does not provide trading advice or place trades. Yahoo Finance availability is external and not guaranteed; the dashboard-facing transport and visualization have not been built yet.
