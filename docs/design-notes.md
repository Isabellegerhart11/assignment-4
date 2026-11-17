# Design notes

> Status: Stage 4 is implemented and verified with backend/frontend tests, a limited AAPL ingest observation, a live browser smoke test using approved BTC-USD fallback, and a deterministic unavailable-state browser check.

## Technology choices

- **Frontend:** Vue 3 with TypeScript and Vite in `frontend/`.
- **Backend:** FastAPI with Uvicorn and typed Pydantic models. `/health`, chronological observation retrieval, and a dashboard WebSocket endpoint exist.
- **Persistence:** SQLite for local, inspectable records. Initialization and an append-only observation repository exist.
- **Market source:** Yahoo Finance through `yfinance.AsyncWebSocket`, plus a bounded `Ticker.history` one-minute seed. The source is external and manually smoke-tested separately from automated tests.
- **Browser transport:** `/ws/market/{symbol}` sends snapshot, candle-revision, and feed-status event types. REST remains useful for health checks and historical retrieval.
- **Charting:** TradingView Lightweight Charts, using a candlestick series and a volume histogram.

The CORS policy allows only `http://localhost:5173`, the local Vue development-server address. The WebSocket subscribes to the one locally configured symbol and sends only normalized/persisted records.

## Data presentation

The dashboard should prominently identify the selected symbol, interval, provider, feed state, source time, receipt time, and current data age. A candle still being formed must be visually or textually identified as provisional.

## Reliability choices

- Persist before browser broadcasting so the database provides an auditable record of what the dashboard received.
- Maintain append-only revisions instead of overwriting changed candles.
- Use reconnect delay for provider failures and typed `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` statuses rather than implying live data.
- Preserve the latest stored chart while a feed is unavailable.
- Treat Yahoo `id` as a source-provided instrument identifier, not proof of a unique event. The duplicate fingerprint includes identifier, timestamps, quote fields, and raw content.
- Use `last_size` for candle volume when available. If it is absent, derive only the non-negative range from at least two `day_volume` values; otherwise record zero. This is an approximation to document in the UI, not exchange-grade trade volume.
- Persisted startup bars are completed historical context; their `raw_payload_json` records that origin. The dashboard explicitly calls the context historical rather than live.
- The frontend applies only the current newest candle incrementally. An older/revised candle rebuilds the two chart series from the stored latest revisions to avoid unsafe arrival-order assumptions.

## Confirmed decisions and remaining work

1. **Symbol:** use `AAPL`; test `BTC-USD` only if needed as a backup. AAPL was used for the Stage 3 live smoke test.
2. **Interval:** one minute. The candle builder explicitly rejects another interval for this deliverable stage.
3. **Startup:** implemented with a default maximum of 60 completed Yahoo one-minute historical bars before the live subscription. The initial context and subsequent live status are separately labelled.
4. **Replay:** 1×, 5×, and 20× are approved but not implemented yet.

## Known limitations

- The tested live AAPL source delivered public quote messages with `id`, `time`, `price`, `last_size`, and `day_volume`; Yahoo may change fields or availability without notice.
- One local Python environment initially could not validate Yahoo's TLS certificate through its system store. Configuring `SSL_CERT_FILE` to certifi's CA bundle preserved verification and enabled the smoke test; disabling certificate verification is not an acceptable workaround.
- AAPL became stale after the market close during a fresh browser attempt. The approved BTC-USD fallback then delivered a browser-visible live update. This is a source-availability observation, not evidence that AAPL is broken.
- `MARKET_FORCE_UNAVAILABLE=true` is a deterministic local UI check and does not simulate a real Yahoo outage.
- Replay controls, indicators, strategy logic, simulated trading, external hosting, GitHub Actions, and the submission video are not implemented.
