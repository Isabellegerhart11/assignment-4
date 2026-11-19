# Evidence log

This log distinguishes live-provider observations from deterministic mocked/local verification. It contains no credentials, database contents, or private data.

| Date | Change or check | Evidence and result | Limit or decision |
| --- | --- | --- | --- |
| 2026-11-17 | Stages 1–2 project, FastAPI, and SQLite foundation | Local repository, documentation, append-only schema/repository, and focused pytest checks created. | AAPL, one-minute candles, historical seed, and 1×/5×/20× replay were user-approved. |
| 2026-11-17 | Stage 3 Yahoo ingestion | A bounded manual AAPL smoke test received and stored two public provider messages through `yfinance.AsyncWebSocket`; deterministic fake-event tests passed. Observed fields included `id`, `time`, `price`, `last_size`, and `day_volume`. | This was a bounded observation, not a service guarantee. Yahoo `id` is not treated as a unique event ID. |
| 2026-11-17 | Stage 4 browser dashboard | Backend tests, frontend state checks, and production build passed. A browser view showed candlesticks, volume, timestamps, data age, a provisional candle, and a provider update using approved `BTC-USD` fallback when post-close AAPL was stale. | AAPL remains primary; BTC-USD was fallback-only evidence. |
| 2026-11-17 | Forced unavailable display | `MARKET_FORCE_UNAVAILABLE=true` retained persisted candles and displayed a clear non-live warning in the local browser. | This is a deterministic local condition, not proof of an external Yahoo outage. |
| 2026-11-19 | Stage 5 replay and verification | Added receipt-time SQLite replay, separate replay WebSocket, 1×/5×/20× Start/Pause/Reset controls, replay labels, pytest/Vitest/Playwright checks, CI workflow, and demo script. Local results: pytest **17 passed, 1 upstream TestClient deprecation warning**; Vitest **3 passed**; TypeScript/Vite production build passed; mocked Playwright Chromium **1 passed**. | Replay caps an individual long receipt-time wait at five seconds before speed scaling; ordering and original timestamps remain unchanged. |
| 2026-11-19 | Stage 5 local browser and clean-checkout verification | The local browser showed a separate Replay mode, 20× selection, `running` state, receipt/source timestamps, candlestick/volume updates, and the stored-record counter advancing from 0 through 33 of 42 during playback. A temporary fresh local clone installed declared Python/Node dependencies and repeated pytest **17 passed (1 warning)**, Vitest **3 passed**, production build, and mocked Playwright **1 passed**. | The clean clone used the exact staged Stage 5 change set; ignored virtual environment, database, dependency, and build files were not added to Git. GitHub Actions result follows the authorized push. |
| 2026-11-19 | GitHub Actions verification | [Part 4.1 checks run #1](https://github.com/Isabellegerhart11/assignment-4/actions/runs/44618254000) completed successfully for commit `c5ee50b` in 51 seconds. | The workflow ran the backend tests, frontend state tests, production build, and mocked Chromium replay test. |

## Live smoke-test record

The live command is deliberately time-bounded and separate from automated tests:

```bash
SSL_CERT_FILE=/path/to/certifi/cacert.pem PYTHONPATH=backend \
  .venv/bin/python backend/scripts/live_smoke.py --symbol AAPL --seconds 20 --event-limit 2
```

On 2026-11-17 it stored two AAPL observations. The first local attempt exposed a machine certificate-store issue; using certifi's CA bundle kept normal TLS verification enabled. Disabling TLS verification is not an acceptable workaround.

## Final-submission evidence still needed

1. Record the 30–60 second demonstration using [`demo-script.md`](demo-script.md).
2. Upload it somewhere the instructor can access and put the accessible link in `report.md`.
3. Confirm the final GitHub Actions run is green and that the repository remains accessible to the instructor.
