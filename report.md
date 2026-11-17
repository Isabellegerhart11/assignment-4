# Assignment 4 — Part 4.1 Report

> Submission draft. Update all placeholders only after the required functionality, verification, commit, and video are complete.

## Submission links

- **GitHub repository:** _To be created_
- **Submitted commit:** _To be selected after final verification_
- **30–60 second demonstration video:** _To be recorded and linked_

## Completed work

Stage 1 established the local repository and documentation structure. Stage 2 added the FastAPI backend foundation, restricted local CORS configuration, SQLite initialization, and an append-only observation repository. Automated tests cover database initialization, duplicate suppression, revisions, out-of-order retrieval, the health endpoint, and CORS behavior. The dashboard, Yahoo Finance adapter, WebSocket endpoint, chart, seed loading, replay controls, and unavailable-feed behavior remain unimplemented.

## Design decisions

The current backend uses FastAPI, typed Pydantic models, and local SQLite. The SQLite repository appends revisions instead of overwriting changed candle evidence, suppresses duplicate normalized observations, and returns stored observations in deterministic candle/revision order. The approved future design uses `AAPL` one-minute candles, a limited historical seed before live updates, and 1×/5×/20× replay controls. Detailed decisions are documented in [`docs/design-notes.md`](docs/design-notes.md), [`docs/data-flow.md`](docs/data-flow.md), and [`docs/sqlite-schema.md`](docs/sqlite-schema.md).

## Verification

The local command `.venv/bin/pytest` passed 5 tests on 2026-11-17. Backend verification is documented in [`docs/testing.md`](docs/testing.md). Live-source, frontend, browser-WebSocket, chart, persistence/replay UI, and unavailable-feed verification remain outstanding.

## Remaining limitations

The Part 4.1 live dashboard requirements remain to be implemented and verified: Yahoo Finance streaming, browser WebSockets, charting and volume display, historical seeding, replay controls, live data-age/status UI, unavailable-feed handling, and demonstration evidence.

## Supporting documentation and evidence

- [README](README.md)
- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing strategy](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [AI-use disclosure](AI-USE.md)
