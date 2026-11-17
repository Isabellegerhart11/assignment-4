# Planned data flow

> Status: the SQLite persistence portion is implemented and tested. The Yahoo Finance adapter, WebSocket hub, and Vue dashboard remain planned.

```text
Yahoo Finance live updates
        |
        v
FastAPI feed adapter and candle builder
        |------------------------|
        v                        v
SQLite observation history   FastAPI WebSocket hub
                                     |
                                     v
                              Vue dashboard and chart
```

## Live path

1. A future backend adapter will subscribe to the approved primary symbol, `AAPL`, with `BTC-USD` tested as a backup.
2. The implemented typed observation model requires a source, symbol, candle interval, source time, receipt time, OHLCV values, and completion state. The approved default interval for the future feed is one minute.
3. The implemented SQLite repository persists the normalized observation before any future broadcast, suppresses duplicates, and appends changed logical candles as revisions.
4. A future WebSocket hub will send typed candle or feed-status events to subscribed browser clients.
5. A future dashboard will update its candlestick and volume chart and show the source, latest source timestamp, latest receipt timestamp, data age, and feed state.

## Retrieval and replay path

1. A future dashboard will request stored observations for a symbol, interval, and time range.
2. The implemented repository returns all stored revisions in chronological candle order, then revision order.
3. A future replay service will send the same event shape used by the live path at the approved 1×, 5×, or 20× speed.
4. The future dashboard will label the mode as replay rather than live.

## Feed states

The planned states are `connecting`, `live`, `stale`, `reconnecting`, `unavailable`, and `replay`. A failure must leave stored data visible while making the failure and the age of the newest data obvious.

## Evidence to capture

- A live event arriving from Yahoo Finance.
- The corresponding persisted observation.
- The browser WebSocket event and chart update.
- Retrieval/replay of stored observations.
- A controlled unavailable-feed state.
