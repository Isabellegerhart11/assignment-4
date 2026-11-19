# Part 4.1 demo script (about 50 seconds)

Prepare the dashboard with persisted observations already present. If the live `AAPL` source is stale, briefly mention the approved `BTC-USD` fallback or show the previously captured live evidence; do not claim live status when it is unavailable.

| Time | Show | Say |
| --- | --- | --- |
| 0–8 sec | Live dashboard header, `AAPL · 1 minute`, Yahoo source, status, and data-age cards. | “This Vue and FastAPI dashboard receives one-minute Yahoo Finance data through yfinance. It shows the source, feed status, source time, receipt time, and current data age.” |
| 8–17 sec | Candlestick chart and volume bars; point to provisional note. | “The chart uses candlesticks and volume. The current candle is labelled provisional until a later one-minute interval finalizes it.” |
| 17–25 sec | Briefly show a persisted value/retrieval endpoint or say it was stored before display. | “Every received observation is saved in SQLite before it is sent to the browser. Changed candles are immutable revisions, so duplicates, corrections, and late arrivals remain auditable.” |
| 25–40 sec | Click **Replay persisted data**, select **20×**, then **Start**. Show the Replay mode alert, playback count, timestamps, and chart updating. | “Replay is a separate WebSocket path. It replays original SQLite observations in receipt-time order at 1×, 5×, or 20×, preserving original source and receipt timestamps. The page explicitly says these records are replayed, not live.” |
| 40–47 sec | Click Pause, Reset, or show replay count and a corrected earlier candle. | “Pause and Reset control playback. The chart safely reconciles a revised or out-of-order candle instead of assuming messages arrive in candle order.” |
| 47–55 sec | Start backend with `MARKET_FORCE_UNAVAILABLE=true` or show the deterministic unavailable screen. | “This is the deterministic unavailable-feed state. It keeps persisted values visible but prominently says the chart is not claiming live data.” |

Keep the recording between 30 seconds and 1 minute. Before uploading, replace the video placeholder in [`report.md`](../report.md) with an accessible URL and confirm the repository link and submitted commit are correct.
