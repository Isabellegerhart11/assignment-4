import asyncio
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from app.database import initialize_database
from app.market_data import (
    MarketIngestionService,
    OneMinuteCandleBuilder,
    YahooFinanceFeedAdapter,
    YahooMessageNormalizer,
)
from app.models import FeedState, MarketTick, PersistenceAction
from app.repository import ObservationRepository


OBSERVED_YAHOO_MESSAGE = {
    "id": "AAPL",
    "price": 350.935,
    "time": "1794947713000",
    "day_volume": "22544500",
    "last_size": "100",
    "market_hours": 1,
    "exchange": "NMS",
    "quote_type": 8,
    "price_hint": "2",
    "change": -1.8450012,
    "change_percent": -0.52298915,
}


def make_tick(
    *,
    timestamp: datetime,
    price: str,
    last_size: str = "10",
    payload_suffix: str = "",
) -> MarketTick:
    return MarketTick(
        source="yahoo-finance",
        source_observation_id="AAPL",
        symbol="AAPL",
        source_time_utc=timestamp,
        received_at_utc=timestamp,
        price=Decimal(price),
        last_size=Decimal(last_size),
        day_volume=None,
        raw_payload_json=json.dumps({"id": "AAPL", "price": price, "suffix": payload_suffix}),
    )


def test_normalizer_handles_observed_yahoo_message_shape() -> None:
    received_at = datetime(2026, 11, 17, 14, 35, tzinfo=UTC)

    tick = YahooMessageNormalizer().normalize(
        OBSERVED_YAHOO_MESSAGE,
        received_at_utc=received_at,
    )

    assert tick is not None
    assert tick.source == "yahoo-finance"
    assert tick.symbol == "AAPL"
    assert tick.source_observation_id == "AAPL"
    assert tick.source_time_utc == datetime.fromtimestamp(1794947713, tz=UTC)
    assert tick.received_at_utc == received_at
    assert tick.price == Decimal("350.935")
    assert tick.last_size == Decimal("100")
    assert tick.day_volume == Decimal("22544500")
    assert json.loads(tick.raw_payload_json)["exchange"] == "NMS"


def test_candle_builder_persists_provisional_final_and_out_of_order_revisions(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    service = MarketIngestionService(
        ObservationRepository(database_path),
        candle_builder=OneMinuteCandleBuilder(),
    )
    start = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)

    first = service.ingest_tick(
        make_tick(timestamp=start.replace(second=10), price="100", last_size="10", payload_suffix="1")
    )
    second_tick = make_tick(
        timestamp=start.replace(second=45), price="102", last_size="20", payload_suffix="2"
    )
    second = service.ingest_tick(second_tick)
    next_minute = service.ingest_tick(
        make_tick(
            timestamp=datetime(2026, 11, 17, 14, 31, 1, tzinfo=UTC),
            price="101",
            last_size="5",
            payload_suffix="3",
        )
    )
    duplicate = service.ingest_tick(second_tick)
    correction = service.ingest_tick(
        make_tick(timestamp=start.replace(second=20), price="99", last_size="5", payload_suffix="4")
    )

    stored = ObservationRepository(database_path).list_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert [result.action for result in first] == [PersistenceAction.INSERTED]
    assert [result.action for result in second] == [PersistenceAction.REVISED]
    assert [result.action for result in next_minute] == [
        PersistenceAction.REVISED,
        PersistenceAction.INSERTED,
    ]
    assert duplicate == []
    assert [result.action for result in correction] == [PersistenceAction.REVISED]
    assert [(record.candle_start_at_utc, record.revision) for record in stored] == [
        (start, 1),
        (start, 2),
        (start, 3),
        (start, 4),
        (datetime(2026, 11, 17, 14, 31, tzinfo=UTC), 1),
    ]
    final_correction = stored[3]
    assert final_correction.is_complete is True
    assert final_correction.open == Decimal("100")
    assert final_correction.high == Decimal("102")
    assert final_correction.low == Decimal("99")
    assert final_correction.close == Decimal("102")
    assert final_correction.volume == Decimal("35")


def test_adapter_uses_fake_websocket_and_reports_connecting_then_live() -> None:
    subscribed = []
    statuses = []
    ticks = []
    stop_event = asyncio.Event()

    class FakeSocket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def subscribe(self, symbols):
            subscribed.extend(symbols)

        async def listen(self, handler):
            await handler(OBSERVED_YAHOO_MESSAGE)
            await asyncio.Event().wait()

    async def on_tick(tick):
        ticks.append(tick)
        stop_event.set()

    async def on_status(status):
        statuses.append(status.state)

    adapter = YahooFinanceFeedAdapter(
        "aapl",
        on_tick=on_tick,
        on_status=on_status,
        websocket_factory=lambda **_: FakeSocket(),
        stale_after_seconds=1,
        reconnect_delay_seconds=0,
    )
    asyncio.run(adapter.run(stop_event))

    assert subscribed == ["AAPL"]
    assert [status for status in statuses] == [FeedState.CONNECTING, FeedState.LIVE]
    assert len(ticks) == 1
    assert adapter.status.state is FeedState.LIVE


def test_adapter_reports_reconnecting_and_unavailable_for_fake_failures() -> None:
    statuses = []

    class FailingSocket:
        async def __aenter__(self):
            raise ConnectionError("simulated provider failure")

        async def __aexit__(self, *_):
            return None

    async def on_status(status):
        statuses.append(status.state)

    adapter = YahooFinanceFeedAdapter(
        "AAPL",
        on_tick=lambda _: None,
        on_status=on_status,
        websocket_factory=lambda **_: FailingSocket(),
        reconnect_delay_seconds=0,
        max_reconnect_attempts=2,
    )
    asyncio.run(adapter.run(asyncio.Event()))

    assert statuses == [
        FeedState.CONNECTING,
        FeedState.RECONNECTING,
        FeedState.CONNECTING,
        FeedState.UNAVAILABLE,
    ]


def test_adapter_reports_stale_when_fake_feed_sends_no_valid_quote() -> None:
    statuses = []
    stop_event = asyncio.Event()

    class SilentSocket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def subscribe(self, _symbols):
            return None

        async def listen(self, _handler):
            await asyncio.Event().wait()

    async def on_status(status):
        statuses.append(status.state)
        if status.state is FeedState.STALE:
            stop_event.set()

    adapter = YahooFinanceFeedAdapter(
        "AAPL",
        on_tick=lambda _: None,
        on_status=on_status,
        websocket_factory=lambda **_: SilentSocket(),
        stale_after_seconds=0.01,
        reconnect_delay_seconds=0,
    )
    asyncio.run(adapter.run(stop_event))

    assert statuses == [FeedState.CONNECTING, FeedState.STALE]
    assert adapter.status.state is FeedState.STALE
