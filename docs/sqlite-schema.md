# SQLite schema design

> Status: implemented by `backend/app/database.py`. Startup runs idempotent schema initialization; a separate migration framework is not needed while the schema is still at its first version.

## `market_observations`

Each row is an immutable normalized version of one candle observation.

| Field | Purpose |
| --- | --- |
| `observation_id` | Application-generated UUID; stable identity for this stored version. |
| `source` | Data provider identifier, initially `yahoo-finance`. |
| `source_observation_id` | Provider identifier when supplied; otherwise null. The observed Yahoo `id` is an instrument identifier (`AAPL`), not assumed to be a unique tick identifier. |
| `symbol` | Normalized instrument symbol. |
| `interval_seconds` | Candle interval; Stage 3 accepts the approved 60-second interval. |
| `candle_start_at_utc` | Start of the candle interval in UTC. |
| `source_time_utc` | Time reported by the source, when available. |
| `received_at_utc` | UTC time the backend received the message. |
| `open`, `high`, `low`, `close`, `volume` | Normalized OHLCV values. |
| `revision` | Monotonically increasing version for the logical candle. |
| `is_complete` | Whether the candle interval has closed. |
| `payload_hash` | Canonical-content hash for duplicate detection. |
| `raw_payload_json` | Compact public provider payload retained for troubleshooting; seeded records include `record_kind: historical_context`. It must never contain credentials or private data. |

## Logical identity and indexes

A logical candle is identified by `(source, symbol, interval_seconds, candle_start_at_utc)`. A unique index on that identity plus `revision` preserves each version. Indexes should also support retrieval by symbol, interval, and candle start time.

## Ingestion rules

- **Duplicate:** the candle builder first suppresses an identical normalized source event. The repository then suppresses any matching logical-candle content hash, retaining the existing row.
- **Revision:** changed values for an existing logical candle append a row with the next revision. The payload hash excludes local receipt metadata and raw troubleshooting JSON, so a repeat with only a later receipt time does not manufacture a revision. Earlier rows remain available for audit and replay analysis.
- **Out of order:** the builder uses the source timestamp to place a tick in its one-minute interval. A non-duplicate tick for an already closed interval produces a new final revision. Retrieval and replay sort by candle time and then revision.
- **Completion:** the active candle is stored with `is_complete = false`. The first tick in a later minute stores the prior interval as a newer `is_complete = true` revision.

The current DDL creates the table, logical-candle revision constraint, duplicate-content constraint, and a replay-order index. Database initialization and the repository rules are covered by automated tests in `backend/tests/`.

## Dashboard query and seed use

The WebSocket snapshot uses the newest revision for each logical candle, ordered by candle start, so the chart does not draw multiple bars for the same minute. The REST retrieval endpoint intentionally continues to return all revisions for audit and future replay. At startup, the limited historical seed creates completed observations under the same Yahoo source and marks their raw context as historical; the dashboard labels the initial context accordingly rather than representing it as live.
