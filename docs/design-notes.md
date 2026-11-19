# Design notes

## Implemented technology structure

- **Frontend:** Vue 3, TypeScript, Vite, and TradingView Lightweight Charts in `frontend/`.
- **Backend:** FastAPI, Pydantic models, Uvicorn, and two browser-facing WebSockets: `/ws/market/{symbol}` for live dashboard traffic and `/ws/replay/{symbol}` for stored playback.
- **Persistence:** local SQLite initialized idempotently at startup. The repository is append-only and retains every non-duplicate candle revision.
- **Source:** `yfinance.AsyncWebSocket` for live Yahoo Finance quotes plus a bounded `Ticker.history` one-minute seed.
- **Testing and automation:** pytest, Vitest, a mocked-WebSocket Playwright browser check, and GitHub Actions on pushes and pull requests.

## Why live and replay are separate

Live and replay use different server paths, event names, and browser states. The live WebSocket begins with latest-per-candle historical context and then receives provider status/candle updates. The replay WebSocket begins with an empty chart and emits every stored revision in original receipt-time order. Keeping the paths separate prevents a recorded event from being described as a live provider update.

Replay has `paused`, `running`, and `completed` playback states. It preserves original source/receipt timestamps and event order even if source candle time goes backward. The chart map keeps only the newest revision for each logical candle, while a received older candle or changed revision triggers a safe complete series reconciliation.

## Data handling choices

- Source and receipt times are separate UTC fields; receipt time represents local arrival order.
- Logical candle identity is `(source, symbol, interval_seconds, candle_start_at_utc)`.
- Exact duplicate normalized content reuses the existing record. Changed logical-candle content appends a revision.
- `is_complete: false` denotes the active minute. A later minute or late correction creates a final revision.
- The initial Yahoo seed is completed historical context, not live streaming.
- Live price volume uses `last_size` when available; absent that, only a non-negative `day_volume` difference can be approximated. This is not exchange-grade trade volume.

## Reliability and limits

- SQLite is written before a browser broadcast so the browser can reconcile against persistent evidence.
- The provider is external. It can be stale, unavailable, or change message fields; deterministic tests use fake Yahoo events and do not prove ongoing availability.
- The forced-unavailable setting is a local UI test only.
- Replay scales receipt-time gaps by 1×, 5×, or 20× and caps an individual long pause at five seconds before scaling. This makes a practical short demonstration but does not recreate multi-hour wall-clock waits.
- This coursework app is observational only. It has no indicators, AI features, simulated trading, real trading, public hosting, or credential storage.

## Approved delivery decisions

The primary symbol is `AAPL`, the backup is `BTC-USD`, the interval is one minute, historical seed length is limited, and replay speeds are 1×, 5×, and 20×. The final remaining deliverable is to record/upload the planned 30–60 second video and place its accessible URL in `report.md`.
