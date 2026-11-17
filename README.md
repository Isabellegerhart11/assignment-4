# Market Workstation — Assignment 4

## Status

Stages 1–4 are complete: the repository, FastAPI/SQLite ingestion backend, local Vue dashboard, persisted Yahoo historical seed, browser WebSocket, chart, deterministic tests, and bounded browser smoke tests exist. Replay controls, indicators, trading behavior, external hosting, and the submission video are still pending or explicitly out of scope.

## Part 4.1 goal

Build a local Vue and FastAPI dashboard that receives live Yahoo Finance market data, displays updating candlesticks and volume, persists observations in SQLite, and supports retrieval and replay. The dashboard must disclose its source, data age, and feed state.

## Current architecture

```text
Yahoo Finance AsyncWebSocket
        |
        v
normalizer -> one-minute candle builder -> append-only SQLite
                                             |
                   |-------------------------|
                   v                         v
GET /api/observations/{symbol}     /ws/market/{symbol}
                                             |
                                             v
                              Vue + Lightweight Charts dashboard

The WebSocket sends a persisted historical-context snapshot first, followed by live candle revisions and typed feed-status transitions.
```

The detailed data flow, schema, design choices, and test strategy are in [`docs/`](docs/).

## Local startup

The backend requires Python 3.11 or later. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
../.venv/bin/uvicorn app.main:app --reload
```

If your Python installation cannot locate its trusted certificate store, first run `.venv/bin/python -m certifi` and use the printed path as `SSL_CERT_FILE` when starting the backend. Do not disable TLS verification.

In a second terminal, start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The health endpoint is `http://127.0.0.1:8000/health`. Startup creates the ignored SQLite database at `data/market.db` unless `MARKET_DB_PATH` is set. CORS permits the local Vite address, `http://localhost:5173`.

No credentials are required. Optional local-only settings are `MARKET_SYMBOL` (default `AAPL`), `MARKET_HISTORY_LIMIT` (default `60` one-minute bars), `MARKET_SEED_HISTORY`, and `MARKET_ENABLE_LIVE_FEED`. To demonstrate the non-live display deterministically, set `MARKET_FORCE_UNAVAILABLE=true`; it does not contact Yahoo and retains any already persisted chart data.

Run the backend tests from the repository root:

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
```

The retrieval endpoint returns all stored versions in chronological candle/revision order:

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

- FastAPI application factory with typed `/health`, chronological observation retrieval, and `/ws/market/{symbol}` endpoints.
- A dashboard session that seeds a limited set of persisted, completed one-minute Yahoo bars before running the live feed.
- A WebSocket snapshot event, live candle-revision event, and feed-status event, each carrying the relevant source/receipt timestamps.
- Vue 3 + Vite + TypeScript dashboard in `frontend/` with TradingView Lightweight Charts candlesticks and volume bars.
- Idempotent SQLite initialization for append-only market observations.
- `yfinance.AsyncWebSocket` adapter for the approved `AAPL` source, with `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` states.
- Typed Yahoo-message normalization, including source time, local receipt time, source identifier when available, and compact raw payload JSON.
- One-minute candle building: active candles are provisional and a later interval finalizes them through an append-only revision. Out-of-order corrections create a new final revision.
- Frontend source/data-age/status presentation, a clear provisional-candle note, and a prominent stale/unavailable warning that retains persisted values without calling them live.
- Automated backend and frontend state tests for the WebSocket contract, historical seed, revisions, out-of-order reconciliation, and unavailable status.

## Scope

This application is for coursework and simulated observation/replay only. It does not provide trading advice or place trades. Yahoo Finance availability is external and not guaranteed. Replay controls and a final submission video are not implemented yet.
