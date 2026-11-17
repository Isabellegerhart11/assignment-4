# Testing strategy

> Status: a backend pytest suite now exists for database initialization, repository behavior, the health endpoint, and local-only CORS. Its latest local run passed all 5 tests. The source, WebSocket, frontend, browser, replay, and live smoke tests remain future work.

## Backend tests

- Normalize representative Yahoo messages and reject invalid data.
- Build provisional and completed candles from ordered events.
- Verify SQLite initialization and retrieval ordering. **Implemented.**
- Verify duplicate suppression, append-only revisions, and out-of-order observations. **Implemented.**
- Verify source-time/receipt-time storage and data-age calculation.
- Verify WebSocket live broadcasts, replay events, client disconnects, and unavailable-feed status transitions. **Planned.**

## Current test files

- `backend/tests/test_database.py`: schema creation and idempotent database initialization.
- `backend/tests/test_repository.py`: duplicate suppression, append-only revision storage, and chronological retrieval after out-of-order arrival.
- `backend/tests/test_main.py`: health response, startup database initialization, and CORS restriction to `http://localhost:5173`.

## Frontend tests

- Render source, feed state, data age, and provisional-candle information.
- Apply ordinary candle updates and corrections deterministically.
- Distinguish live, stale, unavailable, and replay modes.

## Browser-level checks

- Display candlesticks and volume from a controlled event fixture.
- Connect the dashboard to the backend WebSocket.
- Show persisted-history replay.
- Show a controlled unavailable-feed condition while retaining the latest stored data.

## Live evidence

A separate manual smoke test must confirm an actual Yahoo Finance connection, capture the reported source and timestamps, and document observed limitations. Mocked tests validate application behavior but do not establish live-provider availability.

## Completion criteria for Part 4.1

All automated checks pass, the live path is observed, the unavailable-feed state is demonstrated, and documentation accurately distinguishes planned, mocked, replayed, and live behavior.

## Latest verification

On 2026-11-17, `.venv/bin/pytest` completed with **5 passed in 0.20s**. This establishes only the local backend/database foundation; it does not establish Yahoo Finance availability or any live streaming behavior.
