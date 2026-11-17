# AI-use disclosure

This document records AI-assisted work for Assignment 4. Keep entries specific, accurate, and free of credentials or private third-party content.

| Date | Tool or model | Use | Human review and outcome |
| --- | --- | --- | --- |
| 2026-11-17 | Codex (GPT-5) | Reviewed the assignment brief, inspected the empty workspace, proposed the staged architecture, and created the Stage 1 documentation scaffold at the user's direction. | The user reviewed the proposed plan and explicitly approved Stage 1 only. No application code or external service was created. |
| 2026-11-17 | Codex (GPT-5) | Created the approved Stage 2 FastAPI, SQLite, and backend-test foundation; updated documentation to distinguish implemented behavior from planned work. | The user approved the `AAPL`, one-minute, historical-seed, and replay-speed decisions. The user will review test results before Stage 3. |
| 2026-11-17 | Codex (GPT-5) | Implemented the user-approved Stage 3 Yahoo Finance ingestion adapter, typed normalizer/status model, one-minute candle revisions, retrieval endpoint, deterministic fake-feed tests, and the bounded smoke-test script. | The user authorized adding `yfinance` and a limited AAPL Yahoo request. The full backend suite passed, and the manually bounded live test stored two public AAPL observations. The user should review the remaining frontend and browser-WebSocket work before Stage 4. |
| 2026-11-17 | Codex (GPT-5) | Implemented the user-approved Stage 4 Vue/Vite/TypeScript dashboard, TradingView Lightweight Charts view, historical seed, browser WebSocket session, frontend/backend tests, and local browser checks. | The user authorized package installation and limited Yahoo requests. AAPL was retained as the primary source; after its post-close stale result, the approved BTC-USD fallback delivered a browser-visible live event. A separate local forced-unavailable check verified the warning state without claiming an external outage. |

Future entries should state what the tool was asked to do, the resulting files or decision, and the user's review or verification.
