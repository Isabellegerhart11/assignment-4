# Agent instructions

## Scope and safety

- Work only on the local coursework application unless the user explicitly authorizes an external action.
- Do not commit credentials, tokens, `.env` files, raw private data, or personal information.
- Do not create a GitHub repository, push code, upload evidence, or make network-side changes without explicit approval.
- Keep all trading-related behavior observational or simulated; do not place trades.

## Engineering expectations

- Keep the Vue frontend, FastAPI backend, SQLite persistence, and documentation in sync.
- Treat source time and receipt time as separate UTC values. Preserve immutable observation revisions rather than overwriting historical evidence.
- Clearly distinguish live, replayed, mocked, stale, and unavailable data in both the UI and documentation.
- Keep the dashboard WebSocket contract consistent: send a persisted snapshot before future candle/status events, and reconcile an out-of-order revision from the newest persisted version rather than assuming arrival order.
- Label the limited Yahoo seed as historical context. A forced unavailable mode is only deterministic local evidence and must not be described as a live-provider failure.
- Add or update focused automated tests with every behavior change. Do not claim a live Yahoo Finance integration was verified unless it was actually exercised.
- Before finishing a change, run the relevant checks and update the README, design notes, and evidence log when their content changes.

## Review workflow

- Prefer small, reviewable stages.
- Summarize files changed, verification performed, assumptions, and limitations after each stage.
- Ask before actions that broaden scope, install dependencies, create external resources, or require a material product decision.
