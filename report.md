# Assignment 4 — Part 4.1 Report

> Submission draft. Update all placeholders only after the required functionality, verification, commit, and video are complete.

## Submission links

- **GitHub repository:** [github.com/Isabellegerhart11/assignment-4](https://github.com/Isabellegerhart11/assignment-4)
- **Submitted commit:** _To be selected after final verification_
- **30–60 second demonstration video:** _To be recorded and linked_

## Completed work

Stage 1 established the local repository and documentation structure. Stage 2 added the FastAPI backend foundation, restricted local CORS configuration, SQLite initialization, and an append-only observation repository. Stage 3 added a `yfinance.AsyncWebSocket` ingestion adapter, feed-status model, Yahoo-message normalization, a one-minute provisional/final candle builder, and a chronological observation-retrieval endpoint. The Vue dashboard, browser-facing WebSocket endpoint, chart, historical seed, replay controls, and visual unavailable-feed behavior remain unimplemented.

## Design decisions

The backend uses FastAPI, typed Pydantic models, `yfinance`, and local SQLite. The repository appends revisions instead of overwriting changed candle evidence, suppresses duplicate normalized observations, and returns stored observations in deterministic candle/revision order. The feed adapter records `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` states. `AAPL` one-minute candles are the primary demonstration configuration; a limited historical seed before live updates and 1×/5×/20× replay controls are approved future work. Detailed decisions are documented in [`docs/design-notes.md`](docs/design-notes.md), [`docs/data-flow.md`](docs/data-flow.md), and [`docs/sqlite-schema.md`](docs/sqlite-schema.md).

## Verification

On 2026-11-17, `PYTHONPATH=backend .venv/bin/pytest backend/tests -q` passed 11 deterministic tests, including fake Yahoo events for normalization, provisional/final revisions, duplicate suppression, out-of-order corrections, and feed-state transitions. A separate bounded AAPL live smoke test successfully stored two observations through the actual Yahoo adapter and SQLite repository; observed fields included `id`, millisecond-epoch `time`, `price`, `last_size`, and `day_volume`. Backend verification and its TLS limitation are documented in [`docs/testing.md`](docs/testing.md) and [`docs/evidence-log.md`](docs/evidence-log.md). The frontend, browser WebSocket, chart, replay UI, data-age display, and visual unavailable-feed evidence remain outstanding.

## Remaining limitations

The remaining Part 4.1 work is the live dashboard: Vue setup, browser WebSocket broadcasts, candlestick/volume chart, historical seeding, replay controls, live data-age/status UI, unavailable-feed presentation, and a 30–60 second demonstration video. Yahoo Finance is external and can change or become unavailable; the smoke test is evidence of one observation, not a service guarantee.

## Supporting documentation and evidence

- [README](README.md)
- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing strategy](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [AI-use disclosure](AI-USE.md)
