# Market-data data flow

> Status: live ingestion, SQLite persistence, the live dashboard, replay, deterministic tests, and CI are implemented. The recorded demonstration video is still pending.

```text
Yahoo Finance AsyncWebSocket quote
        │
        v
normalizer ──> one-minute candle builder ──> append-only SQLite revisions
                                                    │
                      ┌─────────────────────────────┼────────────────────────────┐
                      v                             v                            v
         GET /api/observations/{symbol}   /ws/market/{symbol}        /ws/replay/{symbol}
             candle/revision audit order    snapshot + live events       receipt-time playback
```

## Live ingestion and dashboard path

1. `YahooFinanceFeedAdapter` subscribes to `AAPL` with `yfinance.AsyncWebSocket`; `BTC-USD` is only an approved fallback.
2. `YahooMessageNormalizer` records the provider, normalized symbol, source time, UTC receipt time, source identifier when available, and compact raw public payload JSON.
3. `OneMinuteCandleBuilder` writes the active candle as provisional (`is_complete: false`). A later minute finalizes the prior candle with a new append-only revision. A late tick for a closed minute makes another final revision.
4. The repository suppresses exact normalized duplicates and preserves changed revisions. It persists before the dashboard session broadcasts an event.
5. Startup fetches up to 60 completed Yahoo one-minute bars. Those rows are marked in raw context as `historical_context`; the dashboard calls them historical context, never live streaming.
6. `/ws/market/{symbol}` sends a `snapshot` of the newest revision per candle before it sends future `candle` or `feed_status` events. A browser incrementally updates only the newest candle and rebuilds the chart for an earlier revision.

## Replay path

1. The user selects **Replay persisted data**, which opens a separate `/ws/replay/{symbol}` connection. The active live connection remains separate and is not re-labelled as replay.
2. The backend loads all immutable revisions from SQLite ordered by `received_at_utc`, then stable creation/identity ties. Therefore a previously received later-minute candle can be displayed before an earlier-minute candle, exactly as the backend originally observed it.
3. The server sends an empty `replay_snapshot` and a `replay_status` event first. It then accepts `replay_control` messages for `start`, `pause`, and `reset`; `start` accepts only the approved speeds: 1×, 5×, or 20×.
4. Each `replay_candle` retains its original source and receipt timestamps and original revision. The Vue state uses the same safe reconciliation logic as live data, so an older revision rebuilds the chart rather than assuming arrival order.
5. The dashboard explicitly displays **Replay mode**, a replay state, the original timestamps, and that stored records are **not live data**. It does not show a live data-age claim while replay is active.
6. Relative receipt-time delays are divided by the selected speed. Very long gaps are capped at five seconds before scaling so a recorded session can be demonstrated; the stored ordering and timestamps are not altered.

## Feed and evidence states

The Yahoo adapter reports `connecting`, `live`, `stale`, `reconnecting`, and `unavailable`. The replay transport uses the distinct playback states `paused`, `running`, and `completed`, rather than a provider-feed state. `MARKET_FORCE_UNAVAILABLE=true` remains a deterministic local display check, not an assertion that Yahoo itself failed.

Evidence is captured in [`evidence-log.md`](evidence-log.md). The planned 30–60 second walkthrough is in [`demo-script.md`](demo-script.md).
