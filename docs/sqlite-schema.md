# SQLite schema and replay rules

`backend/app/database.py` initializes the local SQLite schema idempotently. The default ignored database is `data/market.db`; set `MARKET_DB_PATH` for another local path. No credential is required or stored.

## `market_observations`

Each row is one immutable normalized candle version.

| Field | Purpose |
| --- | --- |
| `observation_id` | Application-generated UUID for this stored version. |
| `source`, `source_observation_id`, `symbol` | Provider identity, available provider identifier, and normalized instrument. Yahoo `id` is treated as an instrument identifier, not a unique event ID. |
| `interval_seconds`, `candle_start_at_utc` | Logical one-minute candle identity. |
| `source_time_utc` | Time reported by Yahoo when available. |
| `received_at_utc` | UTC time the backend received the observation. This is the replay sequence time. |
| `open`, `high`, `low`, `close`, `volume` | Normalized OHLCV values. |
| `revision` | Positive immutable version number for the logical candle. |
| `is_complete` | Whether the candle is final rather than the active provisional minute. |
| `payload_hash` | Canonical content fingerprint used for duplicate suppression. |
| `raw_payload_json` | Compact public payload retained for troubleshooting; seed rows identify `historical_context`. |
| `created_at_utc` | UTC application persistence time used as a stable tie-breaker. |

## Constraints and indexes

The logical candle is `(source, symbol, interval_seconds, candle_start_at_utc)`.

- A unique constraint on logical candle plus `revision` preserves each version.
- A unique constraint on logical candle plus `payload_hash` suppresses an identical normalized content repeat.
- A candle/revision index supports audit retrieval and latest-revision dashboard snapshots.
- A receipt-order index on source/symbol/interval/receipt/creation/identity supports deterministic replay ordering.

## Ingestion and replay behavior

| Case | Stored result | Dashboard/replay behavior |
| --- | --- | --- |
| Exact duplicate | No new row; existing version is returned. | No duplicate chart event. |
| Changed candle | New row with next revision. | Live or replay safely reconciles the latest candle map. |
| Out-of-order arrival | Uses source time to select the logical minute; appends a changed closed-candle revision when needed. | Replay still emits the arrival in `received_at_utc` order. |
| Active minute | Stored as `is_complete: false`. | The UI notes that the active candle is provisional. |
| Later interval/late correction | Appends a final revision. | The previous logical candle becomes complete without deleting evidence. |

`GET /api/observations/{symbol}` returns all rows in candle-start then revision order for audit. `/ws/replay/{symbol}` instead calls `list_replay_observations`, which returns all rows in receipt-time order and preserves original source/receipt values in each WebSocket event.
