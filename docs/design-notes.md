# Design notes

> Status: initial decisions and open questions for Part 4.1.

## Technology choices

- **Frontend (planned):** Vue 3 with TypeScript and Vite.
- **Backend:** FastAPI with Uvicorn and typed Pydantic models. A `/health` endpoint and application factory now exist.
- **Persistence:** SQLite for local, inspectable records. Initialization and an append-only observation repository now exist.
- **Market source (planned):** Yahoo Finance through the `yfinance` asynchronous WebSocket client, subject to live message-shape verification.
- **Browser transport (planned):** a FastAPI WebSocket endpoint; REST remains useful for health checks and historical retrieval.
- **Charting (planned):** TradingView Lightweight Charts, using a candlestick series and a volume histogram.

The current CORS policy allows only `http://localhost:5173`, the planned local Vue development-server address. No browser endpoint has been created yet.

## Data presentation

The dashboard should prominently identify the selected symbol, interval, provider, feed state, source time, receipt time, and current data age. A candle still being formed must be visually or textually identified as provisional.

## Reliability choices

- Persist before broadcasting so the database provides an auditable record of what the dashboard received.
- Maintain append-only revisions instead of overwriting changed candles.
- Use reconnect backoff for provider failures and show `stale` or `unavailable` rather than implying live data.
- Preserve the latest stored chart while a feed is unavailable.

## Decisions requiring confirmation before implementation

1. Demonstration symbol: use `AAPL`; test `BTC-USD` as a backup if Yahoo availability is more dependable.
2. Default candle interval: one minute.
3. Startup behavior: load a limited Yahoo historical seed, then apply live updates while clearly labeling historical, live, and replayed data.
4. Replay controls: 1×, 5×, and 20× with clear replay labeling.

## Known limitation

Yahoo Finance and `yfinance` availability, timing, and message fields must be verified after the feed adapter exists. Frequent browser updates alone must not be represented as proof that the source is current.
