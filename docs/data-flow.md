# Market-data data flow

> Status: the Yahoo adapter, normalizer, one-minute candle builder, SQLite persistence, historical seed, browser WebSocket, and Vue dashboard are implemented. Replay is still planned.

```text
Yahoo Finance `AsyncWebSocket` live quote
        |
        v
feed adapter -> normalizer -> one-minute candle builder
                                      |
                                      v
                         append-only SQLite observations
                              |                       |
                              v                       v
             GET /api/observations/{symbol}     /ws/market/{symbol}
                                                        |
                                                        v
                                     Vue dashboard + candlestick/volume chart
```

## Live path

1. `YahooFinanceFeedAdapter` subscribes to the approved primary symbol, `AAPL`, through `yfinance.AsyncWebSocket`. `BTC-USD` remains a backup only.
2. `YahooMessageNormalizer` requires a symbol (the observed feed supplies `id`), `price`, and `time`; it stores source time, UTC receipt time, provider name, an available raw identifier, and compact raw JSON. The observed Yahoo `time` is epoch milliseconds.
3. `OneMinuteCandleBuilder` sorts ticks by source time, then receipt time, and emits the active candle with `is_complete = false`. The first tick in a newer interval writes a final revision for the prior interval. A later old tick creates another final correction revision.
4. `MarketIngestionService` persists each emission before `MarketDashboardSession` broadcasts it. The repository suppresses exact normalized duplicates and appends non-duplicate revisions.
5. On backend startup, `YahooHistoricalSeeder` fetches at most 60 completed one-minute bars and marks their raw context as `historical_context`. This provides chart context but is never labelled as live streaming.
6. `/ws/market/{symbol}` sends (a) one `snapshot` containing the newest persisted revision of each candle, (b) `candle` events for newly persisted live revisions, and (c) `feed_status` events. Candle events contain their source and receipt timestamps.
7. The Vue client uses incremental chart updates only for a newest candle; a revision to an older candle rebuilds from the authoritative latest snapshot state.

## Retrieval and replay path

1. The dashboard receives current persisted chart context from its WebSocket snapshot; REST remains available for retrieval by a future replay service.
2. The implemented REST endpoint/repository returns all stored revisions in chronological candle order, then revision order.
3. A future replay service will send the same event shape used by the live path at the approved 1×, 5×, or 20× speed.
4. The future dashboard will label the mode as replay rather than live.

## Feed states

The implemented adapter publishes `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` as typed `FeedStatus` values. A stale state follows a configurable period without a valid normalized quote; repeated connection failures end in `unavailable`. The dashboard shows source/receipt times and data age, falling back to the latest persisted candle when a forced-unavailable status has no provider timestamps. `replay` remains a future UI mode.

## Evidence to capture

- A live AAPL event arriving from Yahoo Finance and the corresponding persisted observations. **Captured in Stage 3.**
- Retrieval of chronological persisted revisions. **Covered by automated API test.**
- The browser WebSocket snapshot, live update, source/receipt-time display, and candlestick/volume chart. **Captured in Stage 4 using BTC-USD as the approved fallback after the post-close AAPL feed became stale.**
- Retrieval/replay of stored observations in the dashboard. **Replay is future.**
- A controlled unavailable-feed state in the dashboard. **Captured in Stage 4 with `MARKET_FORCE_UNAVAILABLE=true`; this is deterministic local evidence, not a Yahoo outage.**
