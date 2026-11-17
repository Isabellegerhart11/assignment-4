# Testing strategy

> Status: backend pytest now includes the WebSocket dashboard contract, historical seed, and forced-unavailable behavior; frontend Vitest covers event/state reconciliation. Browser smoke evidence is documented separately below. Replay remains future work.

## Backend tests

- Normalize representative Yahoo messages and reject invalid data. **Implemented with the observed AAPL field shape as a fixture.**
- Build provisional and completed candles from ordered events. **Implemented.**
- Verify SQLite initialization and retrieval ordering. **Implemented.**
- Verify duplicate suppression, append-only revisions, and out-of-order observations. **Implemented.**
- Verify source-time/receipt-time storage. **Implemented for ingestion fixtures.** Data-age display is a frontend task.
- Verify feed transitions for normal, stale, reconnecting, and unavailable conditions. **Implemented with fake sockets.**
- Verify browser WebSocket snapshot/status/candle event contract. **Implemented.**
- Verify limited historical seed records are complete and explicitly historical. **Implemented with fake Yahoo bars.**
- Verify frontend incremental latest-candle handling, out-of-order reconciliation, and unavailable status. **Implemented with Vitest.**
- Verify replay events and disconnect/reconnect behavior beyond the implemented reconnect UI. **Planned.**

## Current test files

- `backend/tests/test_database.py`: schema creation and idempotent database initialization.
- `backend/tests/test_repository.py`: duplicate suppression, append-only revision storage, and chronological retrieval after out-of-order arrival.
- `backend/tests/test_main.py`: health response, startup database initialization, CORS restriction to `http://localhost:5173`, and chronological observation retrieval API.
- `backend/tests/test_market_data.py`: observed Yahoo fixture normalization, provisional/final candle revisions, duplicate suppression, out-of-order correction, and fake adapter status transitions.
- `backend/tests/test_dashboard.py`: fake historical seed, WebSocket snapshot/status/live-candle event contract, and forced-unavailable dashboard status.
- `frontend/src/marketState.test.ts`: snapshot application, incremental newest-candle update, out-of-order revision reconciliation, data-age calculation, and unavailable-state retention.

## Frontend tests

- Render source, feed state, data age, source/receipt times, and provisional-candle information. **Implemented and browser-checked.**
- Apply ordinary candle updates and corrections deterministically. **Implemented in state tests.**
- Distinguish live, stale, and unavailable modes. **Implemented; replay remains planned.**

## Browser-level checks

- Display candlesticks and volume from persisted Yahoo context. **Captured in Stage 4.**
- Connect the dashboard to the backend WebSocket and observe one current provider update. **Captured using BTC-USD fallback.**
- Show persisted-history replay. **Future.**
- Show a controlled unavailable-feed condition while retaining the latest stored data. **Captured using forced local mode.**

## Live evidence

A separate bounded manual smoke test confirms an actual Yahoo Finance connection, captures source/receipt times and message fields, and documents observed limitations. In Stage 4, the browser showed BTC-USD (the approved backup) with `live`, data age `0s`, source/receipt timestamps, 32 persisted chart candles, and a provisional live revision. A separate forced-unavailable browser check retained 32 candles and displayed the non-live warning. Mocked tests validate application behavior but do not establish future provider availability.

## Completion criteria for Part 4.1

All automated checks pass, the live path is observed, the unavailable-feed state is demonstrated in the dashboard, and documentation accurately distinguishes planned, mocked, replayed, and live behavior.

## Latest verification

Stage 4 commands are:

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
cd frontend && npm test && npm run build
```

Final Stage 4 results on 2026-11-17: backend pytest completed with **15 passed, 1 warning in 0.83s** (the warning is FastAPI/Starlette's upstream `TestClient` deprecation notice); frontend Vitest completed with **2 passed**; `vue-tsc` and the Vite production build passed. `npm audit --omit=dev --json` reported **0 production dependency vulnerabilities**. The browser checks use local processes only; the live Yahoo observation remains an external, time-bounded result.
