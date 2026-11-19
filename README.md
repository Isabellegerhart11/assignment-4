# Market Workstation — Assignment 4, Part 4.1

## What this project does

This local coursework application displays one-minute Yahoo Finance market data as candlesticks with volume, persists each received candle revision in SQLite, and offers a visibly separate playback of stored observations. It is observational only; it never places trades.

- **Primary symbol:** `AAPL`; `BTC-USD` is an approved fallback for an unavailable or stale Yahoo feed.
- **Source:** Yahoo Finance through `yfinance`, labelled in the dashboard as `Yahoo Finance via yfinance`.
- **Live path:** a FastAPI WebSocket sends a persisted historical-context snapshot, then live candle revisions and feed-status changes to a Vue dashboard.
- **Replay path:** a separate WebSocket replays all immutable SQLite records in original receipt-time order at 1×, 5×, or 20×. The UI says **Replay mode** and **not live data** throughout playback.

## Architecture

```text
Yahoo Finance AsyncWebSocket ──> normalizer ──> one-minute candle builder
                                                  │
                                                  v
                                     append-only SQLite observations
                                           │                    │
                                           v                    v
                           /ws/market/{symbol}      /ws/replay/{symbol}
                              live dashboard             replay controls
                                           │                    │
                                           └──── Vue + Lightweight Charts ────┘
```

The live snapshot contains the newest persisted revision per candle. Replay intentionally starts from an empty chart and delivers every stored revision, including out-of-order arrivals, by original receipt time.

## Clean-checkout setup

Requirements: Python 3.11+ and a current Node.js LTS release. No credentials are required.

```bash
git clone https://github.com/Isabellegerhart11/assignment-4.git
cd assignment-4
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd frontend
npm ci
npx playwright install chromium
cd ..
```

Start the backend in one terminal:

```bash
PYTHONPATH=backend .venv/bin/uvicorn app.main:app --reload
```

Start the frontend in another:

```bash
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Startup creates the ignored local SQLite database at `data/market.db` and, by default, seeds up to 60 completed one-minute Yahoo bars before it begins the live subscription. That seed is labelled **historical context**, not live data.

If this Python installation cannot locate its trusted certificate store, run `.venv/bin/python -m certifi` and use the displayed CA-bundle path in `SSL_CERT_FILE` while starting the backend. Do not disable TLS verification.

## Local configuration

All settings are optional and local. Never commit a `.env` file, database, virtual environment, or token.

- `MARKET_SYMBOL` — default `AAPL`.
- `MARKET_HISTORY_LIMIT` — default `60` completed one-minute seed bars.
- `MARKET_SEED_HISTORY` and `MARKET_ENABLE_LIVE_FEED` — set either to `false` for isolated local checks.
- `MARKET_FORCE_UNAVAILABLE=true` — deterministic local unavailable-feed display. It is not evidence of a Yahoo outage.
- `MARKET_DB_PATH` — alternate local SQLite path.
- `FRONTEND_ORIGIN` — defaults to `http://localhost:5173` for restricted CORS.

## Replay controls

Select **Replay persisted data**, then choose 1×, 5×, or 20× and use **Start**, **Pause**, or **Reset**. Replay uses `/ws/replay/AAPL`; it preserves each original source and receipt timestamp and delivers rows in receipt-time order. Long gaps are capped at five seconds before speed scaling so a recorded market session remains practical to demonstrate; ordering and original timestamps are never changed.

The retrieval endpoint remains available for audit in candle/revision order:

```text
GET /api/observations/AAPL?source=yahoo-finance&interval_seconds=60
```

## Tests and production build

From the repository root:

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
cd frontend
npm test
npm run build
npm run test:browser
```

The Playwright browser test uses a deterministic mocked local WebSocket and does not contact Yahoo. The separate bounded live smoke test is optional and documented in [`docs/evidence-log.md`](docs/evidence-log.md):

```bash
SSL_CERT_FILE=/path/to/certifi/cacert.pem PYTHONPATH=backend \
  .venv/bin/python backend/scripts/live_smoke.py --symbol AAPL --seconds 20 --event-limit 2
```

## Documentation and submission materials

- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing and CI](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [30–60 second demo script](docs/demo-script.md)
- [AI-use disclosure](AI-USE.md)
- [Submission report draft](report.md)

The final video link is deliberately left as a placeholder in `report.md` until it is recorded and uploaded.
