# SQLite schema design

> Status: implemented by `backend/app/database.py`. Startup runs idempotent schema initialization; a separate migration framework is not needed while the schema is still at its first version.

## `market_observations`

Each row is an immutable normalized version of one candle observation.

| Field | Purpose |
| --- | --- |
| `observation_id` | Application-generated UUID; stable identity for this stored version. |
| `source` | Data provider identifier, initially `yahoo-finance`. |
| `source_observation_id` | Provider identifier when supplied; otherwise null. |
| `symbol` | Normalized instrument symbol. |
| `interval_seconds` | Candle interval, initially proposed as 60 seconds. |
| `candle_start_at_utc` | Start of the candle interval in UTC. |
| `source_time_utc` | Time reported by the source, when available. |
| `received_at_utc` | UTC time the backend received the message. |
| `open`, `high`, `low`, `close`, `volume` | Normalized OHLCV values. |
| `revision` | Monotonically increasing version for the logical candle. |
| `is_complete` | Whether the candle interval has closed. |
| `payload_hash` | Canonical-content hash for duplicate detection. |
| `raw_payload_json` | Optional redacted provider payload for troubleshooting. |

## Logical identity and indexes

A logical candle is identified by `(source, symbol, interval_seconds, candle_start_at_utc)`. A unique index on that identity plus `revision` preserves each version. Indexes should also support retrieval by symbol, interval, and candle start time.

## Ingestion rules

- **Duplicate:** if the same logical candle and payload hash already exist, retain the existing row and do not create a new revision.
- **Revision:** changed values for an existing logical candle append a row with the next revision. Earlier rows remain available for audit and replay analysis.
- **Out of order:** store the observation using its candle time; retrieval and replay sort by candle time and then revision. A correction to an older candle must cause a chart resynchronization rather than silently being discarded.
- **Completion:** the active candle is stored with `is_complete = false`. A final update after the interval closes is stored as a newer revision with `is_complete = true`.

The current DDL creates the table, logical-candle revision constraint, duplicate-content constraint, and a replay-order index. Database initialization and the repository rules are covered by automated tests in `backend/tests/`.
