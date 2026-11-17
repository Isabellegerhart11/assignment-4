# Testing strategy

> Status: a backend pytest suite now covers database/repository behavior, the API, Yahoo normalization/candle ingestion, and fake-feed status transitions. Its latest local run passed all 11 tests. The browser WebSocket, frontend, replay UI, and browser-level evidence remain future work.

## Backend tests

- Normalize representative Yahoo messages and reject invalid data. **Implemented with the observed AAPL field shape as a fixture.**
- Build provisional and completed candles from ordered events. **Implemented.**
- Verify SQLite initialization and retrieval ordering. **Implemented.**
- Verify duplicate suppression, append-only revisions, and out-of-order observations. **Implemented.**
- Verify source-time/receipt-time storage. **Implemented for ingestion fixtures.** Data-age display is a frontend task.
- Verify feed transitions for normal, stale, reconnecting, and unavailable conditions. **Implemented with fake sockets.**
- Verify browser WebSocket live broadcasts, replay events, client disconnects, and UI behavior. **Planned.**

## Current test files

- `backend/tests/test_database.py`: schema creation and idempotent database initialization.
- `backend/tests/test_repository.py`: duplicate suppression, append-only revision storage, and chronological retrieval after out-of-order arrival.
- `backend/tests/test_main.py`: health response, startup database initialization, CORS restriction to `http://localhost:5173`, and chronological observation retrieval API.
- `backend/tests/test_market_data.py`: observed Yahoo fixture normalization, provisional/final candle revisions, duplicate suppression, out-of-order correction, and fake adapter status transitions.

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

A separate bounded manual smoke test confirms an actual Yahoo Finance connection, captures source/receipt times and message fields, and documents observed limitations. On 2026-11-17, the command in the README stored two live AAPL provisional observations through the actual adapter and SQLite repository. Mocked tests validate application behavior but do not establish future live-provider availability.

## Completion criteria for Part 4.1

All automated checks pass, the live path is observed, the unavailable-feed state is demonstrated in the dashboard, and documentation accurately distinguishes planned, mocked, replayed, and live behavior.

## Latest verification

On 2026-11-17, `PYTHONPATH=backend .venv/bin/pytest backend/tests -q` completed with **11 passed in 0.70s**, followed by a successful Python bytecode compilation check. This establishes the backend behavior against deterministic fixtures. A separate, bounded AAPL smoke test established one observed live source connection and SQLite persistence; it does not guarantee future Yahoo Finance availability.
