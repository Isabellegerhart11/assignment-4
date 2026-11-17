# Market-data data flow

> Status: the Yahoo Finance adapter, normalizer, one-minute candle builder, SQLite persistence, and retrieval endpoint are implemented. The browser WebSocket hub and Vue dashboard remain planned.

```text
Yahoo Finance `AsyncWebSocket` live quote
        |
        v
feed adapter -> normalizer -> one-minute candle builder
                                      |
                                      v
                         append-only SQLite observations
                                      |
                                      v
                   GET /api/observations/{symbol} (chronological)

Future: persisted observations + feed status -> browser WebSocket -> Vue/chart
```

## Live path

1. `YahooFinanceFeedAdapter` subscribes to the approved primary symbol, `AAPL`, through `yfinance.AsyncWebSocket`. `BTC-USD` remains a backup only.
2. `YahooMessageNormalizer` requires a symbol (the observed feed supplies `id`), `price`, and `time`; it stores source time, UTC receipt time, provider name, an available raw identifier, and compact raw JSON. The observed Yahoo `time` is epoch milliseconds.
3. `OneMinuteCandleBuilder` sorts ticks by source time, then receipt time, and emits the active candle with `is_complete = false`. The first tick in a newer interval writes a final revision for the prior interval. A later old tick creates another final correction revision.
4. `MarketIngestionService` persists each emission before any future browser broadcast. The repository suppresses exact normalized duplicates and appends non-duplicate revisions.
5. `GET /api/observations/{symbol}` returns all stored revisions ordered by candle time and revision. A future WebSocket hub and dashboard will consume the same typed candle and status information.

## Retrieval and replay path

1. A future dashboard will request stored observations for a symbol, interval, and time range.
2. The implemented REST endpoint/repository returns all stored revisions in chronological candle order, then revision order.
3. A future replay service will send the same event shape used by the live path at the approved 1×, 5×, or 20× speed.
4. The future dashboard will label the mode as replay rather than live.

## Feed states

The implemented adapter publishes `connecting`, `live`, `stale`, `reconnecting`, and `unavailable` as typed `FeedStatus` values. A stale state follows a configurable period without a valid normalized quote; repeated connection failures end in `unavailable`. `replay` remains a future UI mode. A failure must leave stored data visible while making the failure and the age of the newest data obvious.

## Evidence to capture

- A live AAPL event arriving from Yahoo Finance and the corresponding persisted observations. **Captured in Stage 3.**
- Retrieval of chronological persisted revisions. **Covered by automated API test.**
- The browser WebSocket event and chart update. **Future.**
- Retrieval/replay of stored observations in the dashboard. **Future.**
- A controlled unavailable-feed state in the dashboard. **Future; adapter transition has a fake-feed test.**
