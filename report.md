# Assignment 4 — Part 4.1 Report

## Submission links

- **GitHub repository:** [github.com/Isabellegerhart11/assignment-4](https://github.com/Isabellegerhart11/assignment-4)
- **Submitted commit:** [`c5ee50bce4e24b1e890ae0312b5c579f213154ec`](https://github.com/Isabellegerhart11/assignment-4/commit/c5ee50bce4e24b1e890ae0312b5c579f213154ec) — `feat: add market replay and CI`
- **30–60 second demonstration video:** **Placeholder — replace with an accessible video URL after recording.**

## Completed work

The project is a local Vue 3/Vite/TypeScript dashboard with a FastAPI backend and SQLite persistence. It receives Yahoo Finance data through `yfinance.AsyncWebSocket`, builds one-minute candles, displays candlesticks plus volume through TradingView Lightweight Charts, and shows the symbol, provider, source/receipt timestamps, data age, feed status, and provisional-candle state. A bounded Yahoo historical seed supplies visible context before live updates and is explicitly labelled historical rather than live.

Every observation is persisted before broadcast. SQLite preserves UUID identity, source/receipt timestamps, revisions, completion state, and public raw payload context. Exact duplicates are suppressed; changed logical candles append immutable revisions; late or out-of-order updates are placed by source minute and retained for audit.

The dashboard now also supports stored-observation replay. It uses a separate FastAPI WebSocket, replays all revisions in receipt-time order, preserves original timestamps, and has Start, Pause, Reset, 1×, 5×, and 20× controls. Replay is explicitly labelled **Replay mode** and **not live data**. The chart safely reconciles an older/revised candle instead of assuming message arrival order.

## Key design decisions

- `AAPL` is the primary one-minute demonstration symbol; `BTC-USD` is only the approved fallback when the Yahoo AAPL feed is stale or unavailable.
- Live status uses `connecting`, `live`, `stale`, `reconnecting`, and `unavailable`. Replay uses separate `paused`, `running`, and `completed` playback states.
- The live dashboard receives a latest-revision historical-context snapshot before future live events. The replay view starts empty and plays each immutable stored revision in original receipt-time order.
- Relative replay timing is scaled by the selected speed; an individual very long gap is capped at five seconds before scaling so replay stays practical for a short demonstration. Original order and timestamps remain unchanged.
- `MARKET_FORCE_UNAVAILABLE=true` is deterministic local evidence only and is never described as a Yahoo outage.

## Verification

Deterministic pytest checks cover schema initialization, duplicate/revision/out-of-order rules, Yahoo-event normalization and candle building, historical seed, live WebSocket contract, forced unavailable state, and replay receipt-time order/control events (**17 passed; one upstream TestClient deprecation warning**). Vitest covers live and replay client-state reconciliation (**3 passed**). A Playwright Chromium test runs the local Vue UI against a mocked browser WebSocket and verifies replay selection, 20× speed, Start/Pause/Reset controls, non-live labelling, and revised/out-of-order replay events (**1 passed**). TypeScript checking and the Vite production build passed. A temporary clean local clone installed declared dependencies and repeated the same backend/frontend/browser checks successfully. GitHub Actions runs those backend/frontend/browser checks and a production frontend build on pushes and pull requests.

The live provider test remains deliberately separate from deterministic checks. A bounded AAPL smoke test previously stored two public Yahoo events. A browser smoke test displayed the approved BTC-USD fallback live when post-close AAPL became stale. A forced-unavailable local browser check retained chart data and visibly stated that it was not live. The required GitHub Actions workflow [completed successfully](https://github.com/Isabellegerhart11/assignment-4/actions/runs/44618254000) for the submitted Stage 5 implementation commit. Exact local, clean-checkout, and CI results are documented in [`docs/testing.md`](docs/testing.md) and [`docs/evidence-log.md`](docs/evidence-log.md).

## Remaining limitations and final submission step

Yahoo Finance is an external, potentially delayed/unavailable source; these checks establish limited observations, not an availability guarantee. Candle volume can be an approximation when Yahoo does not provide `last_size`. No indicators, trading simulation, AI feature, external deployment, or credentials are included.

Before submitting, record the 30–60 second walkthrough in [`docs/demo-script.md`](docs/demo-script.md), upload it somewhere the instructor can access, replace the video placeholder above, and replace the submitted-commit placeholder with the final pushed hash.

## Supporting documents

- [README](README.md)
- [Data flow](docs/data-flow.md)
- [SQLite schema](docs/sqlite-schema.md)
- [Design notes](docs/design-notes.md)
- [Testing and CI](docs/testing.md)
- [Evidence log](docs/evidence-log.md)
- [Demo script](docs/demo-script.md)
- [AI-use disclosure](AI-USE.md)
