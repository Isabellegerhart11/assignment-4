# Testing and CI

## Local checks

Run these after installing the dependencies described in the [README](../README.md):

```bash
PYTHONPATH=backend .venv/bin/pytest backend/tests -q
cd frontend
npm test
npm run build
npm run test:browser
```

`npm run test:browser` starts a temporary local Vite server and runs a headless Chromium Playwright test. Install its browser once with `npx playwright install chromium`.

## Deterministic backend coverage

- Database initialization and idempotent schema creation.
- Duplicate suppression, append-only revisions, and out-of-order logical-candle retrieval.
- Receipt-time replay ordering, including a later-minute observation received before an earlier-minute observation.
- Yahoo normalizer fields, provisional/final one-minute candles, fake provider status transitions, and source/receipt timestamp storage.
- Historical-seed completion/origin marking.
- Live dashboard WebSocket snapshot/status/candle contract and deterministic forced-unavailable state.
- Replay WebSocket snapshot, approved 20× control, playback progress, preserved revision, reset, and pause contract.

## Deterministic frontend and browser coverage

- Vitest checks historical snapshot application, newest-candle incremental updates, unavailable status retention, and out-of-order revision reconciliation.
- Vitest replay checks the 20× status, receipt-ordered older candle, revision replacement, completed state, and explicit non-live description.
- Playwright opens the dashboard with a mocked local browser WebSocket, enters Replay mode, selects 20×, sends Start/Pause/Reset, emits out-of-order/revised records, and verifies the replay label and reconciled chart count. It never calls Yahoo.

## Live and unavailable evidence

The live Yahoo test is intentionally separate from the deterministic suite. `backend/scripts/live_smoke.py` has a bounded time/event limit and is used only for a manually documented observation. It is not required for CI because provider availability is external. The approved `BTC-USD` fallback is available when AAPL is stale or unavailable.

`MARKET_FORCE_UNAVAILABLE=true` is the repeatable unavailable-display evidence. It preserves any database chart rows and explicitly says the chart is not live; it is not reported as a Yahoo provider outage.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request. The backend job installs Python dependencies and runs pytest. The frontend job runs `npm ci`, Vitest, TypeScript/Vite production build, installs Chromium, and runs the mocked Playwright replay check. The final pushed workflow link and result are recorded in [`evidence-log.md`](evidence-log.md).
