# Evidence log

Use this curated log to connect an intended change or question to the relevant prompt or instruction, resulting files or commit, verification, decision, and remaining uncertainty. Redact credentials, personal information, and private third-party content.

| Date | Intended change or question | Resulting file, diff, or commit | Verification | Decision and remaining uncertainty |
| --- | --- | --- | --- | --- |
| 2026-11-17 | Establish the Part 4.1 project foundation without application code or dependencies. | Initial repository structure, `.gitignore`, root documents, and `docs/` skeleton. | Workspace was empty before Stage 1; Git repository initialized and documentation files created. | Proceed to Stage 2 only after review of the planned symbol, candle interval, and historical-seeding approach. |
| 2026-11-17 | Add the local backend/database foundation while deferring all source, frontend, and browser-transport work. | `backend/app/`, `backend/tests/`, `backend/requirements.txt`, and updated documentation. | `.venv/bin/pytest`: 5 passed in 0.20s. | The selected plan is `AAPL`, one-minute candles, limited historical seeding before live updates, and 1×/5×/20× replay. Yahoo message shape and availability remain unverified until the feed-adapter stage. |

Add focused entries as implementation progresses. Include at least one failed or revised approach before final submission.
