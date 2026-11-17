# Design notes

> Status: Stage 3 backend ingestion is implemented and verified with deterministic fake-feed tests plus one bounded live AAPL smoke test. Frontend and browser-facing features remain open.

## Technology choices

- **Frontend (planned):** Vue 3 with TypeScript and Vite.
- **Backend:** FastAPI with Uvicorn and typed Pydantic models. `/health` and chronological observation retrieval endpoints exist.
- **Persistence:** SQLite for local, inspectable records. Initialization and an append-only observation repository exist.
- **Market source:** Yahoo Finance through `yfinance.AsyncWebSocket`. The adapter, normalizer, feed-status model, and one-minute candle builder exist. The external source is not guaranteed and is manually smoke-tested separately from automated tests.
- **Browser transport (planned):** a FastAPI WebSocket endpoint; REST remains useful for health checks and historical retrieval.
- **Charting (planned):** TradingView Lightweight Charts, using a candlestick series and a volume histogram.

The current CORS policy allows only `http://localhost:5173`, the planned local Vue development-server address. No browser WebSocket endpoint has been created yet.

## Data presentation

The dashboard should prominently identify the selected symbol, interval, provider, feed state, source time, receipt time, and current data age. A candle still being formed must be visually or textually identified as provisional.

## Reliability choices

- Persist before future browser broadcasting so the database provides an auditable record of what the dashboard received.
- Maintain append-only revisions instead of overwriting changed candles.
- Use reconnect delay for provider failures and typed `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` statuses rather than implying live data.
- Preserve the latest stored chart while a feed is unavailable.
- Treat Yahoo `id` as a source-provided instrument identifier, not proof of a unique event. The duplicate fingerprint includes identifier, timestamps, quote fields, and raw content.
- Use `last_size` for candle volume when available. If it is absent, derive only the non-negative range from at least two `day_volume` values; otherwise record zero. This is an approximation to document in the UI, not exchange-grade trade volume.

## Confirmed decisions and remaining work

1. **Symbol:** use `AAPL`; test `BTC-USD` only if needed as a backup. AAPL was used for the Stage 3 live smoke test.
2. **Interval:** one minute. The candle builder explicitly rejects another interval for this deliverable stage.
3. **Startup:** a limited Yahoo historical seed before live updates is approved but not implemented yet. Historical, live, and replayed rows will need distinct UI labels.
4. **Replay:** 1×, 5×, and 20× are approved but not implemented yet.

## Known limitations

- The tested live AAPL source delivered public quote messages with `id`, `time`, `price`, `last_size`, and `day_volume`; Yahoo may change fields or availability without notice.
- One local Python environment initially could not validate Yahoo's TLS certificate through its system store. Configuring `SSL_CERT_FILE` to certifi's CA bundle preserved verification and enabled the smoke test; disabling certificate verification is not an acceptable workaround.
- No historical seed, browser WebSocket endpoint, Vue UI, data-age calculation/display, chart, replay control, or visual unavailable-feed evidence exists yet.
