"""Run one bounded, manual Yahoo Finance ingestion smoke test.

Example:
    SSL_CERT_FILE=/path/to/certifi/cacert.pem PYTHONPATH=backend \
        .venv/bin/python backend/scripts/live_smoke.py --symbol AAPL
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from app.database import initialize_database
from app.market_data import MarketIngestionService, YahooFinanceFeedAdapter
from app.repository import ObservationRepository


async def run_smoke(symbol: str, seconds: float, event_limit: int, database_path: Path) -> None:
    initialize_database(database_path)
    ingestion = MarketIngestionService(ObservationRepository(database_path))
    stop_event = asyncio.Event()
    statuses = []
    persisted = []
    observed_fields: list[str] = []

    async def on_tick(tick) -> None:
        nonlocal observed_fields
        observed_fields = sorted(json.loads(tick.raw_payload_json).keys())
        persisted.extend(ingestion.ingest_tick(tick))
        if len(persisted) >= event_limit:
            stop_event.set()

    async def on_status(status) -> None:
        statuses.append(status.model_dump(mode="json"))

    adapter = YahooFinanceFeedAdapter(symbol, on_tick=on_tick, on_status=on_status)
    runner = asyncio.create_task(adapter.run(stop_event))
    try:
        await asyncio.wait_for(asyncio.shield(runner), timeout=seconds)
    except TimeoutError:
        stop_event.set()
        await runner

    print(
        json.dumps(
            {
                "symbol": symbol.upper(),
                "status": adapter.status.model_dump(mode="json"),
                "observed_fields": observed_fields,
                "persisted_actions": [result.action.value for result in persisted],
                "persisted_observations": [
                    result.observation.model_dump(mode="json") for result in persisted
                ],
            },
            sort_keys=True,
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a bounded Yahoo Finance live smoke test.")
    parser.add_argument("--symbol", default="AAPL")
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--event-limit", type=int, default=2)
    parser.add_argument("--database", type=Path, default=Path("data/market.db"))
    args = parser.parse_args()
    asyncio.run(run_smoke(args.symbol, args.seconds, args.event_limit, args.database))


if __name__ == "__main__":
    main()
