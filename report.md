# Assignment 4 — Part 4.1 Report

> Submission draft. Update all placeholders only after the required functionality, verification, commit, and video are complete.

## Submission links

- **GitHub repository:** [github.com/Isabellegerhart11/assignment-4](https://github.com/Isabellegerhart11/assignment-4)
- **Submitted commit:** _To be selected after final verification_
- **30–60 second demonstration video:** _To be recorded and linked_

## Completed work

Stage 1 established the local repository and documentation structure. Stage 2 added the FastAPI backend foundation, restricted local CORS configuration, SQLite initialization, and an append-only observation repository. Stage 3 added a `yfinance.AsyncWebSocket` ingestion adapter, feed-status model, Yahoo-message normalization, a one-minute provisional/final candle builder, and a chronological retrieval endpoint. Stage 4 added a Vue 3/Vite/TypeScript dashboard with TradingView Lightweight Charts candlesticks and volume, a persisted historical Yahoo context seed, a browser-facing WebSocket, current data-age/source/receipt metadata, revision reconciliation, and a visible unavailable-feed warning.

## Design decisions

The backend uses FastAPI, typed Pydantic models, `yfinance`, and local SQLite. The Vue client receives a persisted snapshot before live candle revisions and typed feed-status changes. The repository appends revisions instead of overwriting changed candle evidence; the dashboard uses the newest revision per candle and safely rebuilds the chart after a correction to an earlier minute. The feed adapter records `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` states. `AAPL` one-minute candles remain the primary configuration; a limited historical seed is labelled as context, not live. Replay controls at 1×/5×/20× remain future work. Detailed decisions are documented in [`docs/design-notes.md`](docs/design-notes.md), [`docs/data-flow.md`](docs/data-flow.md), and [`docs/sqlite-schema.md`](docs/sqlite-schema.md).

## Verification

Stage 4 verification includes deterministic backend tests for the historical seed and WebSocket snapshot/status/candle contract (**15 passed; one upstream `TestClient` deprecation warning**), frontend state tests for incremental updates and out-of-order reconciliation (**2 passed**), a production frontend build, and a production-only dependency audit with no reported vulnerabilities. A bounded browser smoke test showed the persisted chart, status, data age, source/receipt times, and a live Yahoo update. AAPL was used as the primary source and previously passed ingestion checks; it became stale after market close during the fresh browser test, so the approved BTC-USD fallback supplied the observed browser live update. A separate forced-unavailable browser check retained the persisted chart and visibly stated it was not live. Exact commands and results are in [`docs/testing.md`](docs/testing.md) and [`docs/evidence-log.md`](docs/evidence-log.md).

## Remaining limitations

The remaining Part 4.1 work is replay controls at 1×/5×/20×, final submission evidence selection, and a 30–60 second demonstration video. Yahoo Finance is external and can change or become unavailable; the smoke tests are evidence of bounded observations, not a service guarantee. Strategy indicators, simulated trading, AI features, GitHub Actions, and hosting were intentionally not added.

## Supporting documentation and evidence

- [README](README.md)
- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing strategy](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [AI-use disclosure](AI-USE.md)
