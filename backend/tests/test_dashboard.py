import asyncio
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.dashboard import MarketDashboardSession
from app.database import initialize_database
from app.history import HistoricalBar, YahooHistoricalSeeder
from app.main import create_app
from app.models import FeedState, MarketTick, ObservationInput, ReplayState
from app.repository import ObservationRepository
from app.settings import Settings


def make_observation() -> ObservationInput:
    return ObservationInput(
        source="yahoo-finance",
        source_observation_id="AAPL",
        symbol="AAPL",
        interval_seconds=60,
        candle_start_at_utc="2026-11-17T14:30:00Z",
        source_time_utc="2026-11-17T14:30:10Z",
        received_at_utc="2026-11-17T14:30:11Z",
        open="100",
        high="101",
        low="99",
        close="100",
        volume="10",
        is_complete=True,
        raw_payload_json='{"record_kind":"historical_context"}',
    )


def make_live_tick() -> MarketTick:
    return MarketTick(
        source="yahoo-finance",
        source_observation_id="AAPL",
        symbol="AAPL",
        source_time_utc=datetime(2026, 11, 17, 14, 31, 10, tzinfo=UTC),
        received_at_utc=datetime(2026, 11, 17, 14, 31, 11, tzinfo=UTC),
        price=Decimal("102"),
        last_size=Decimal("15"),
        raw_payload_json='{"id":"AAPL","price":102,"time":"1794925870000"}',
    )


def test_historical_seed_persists_completed_context_with_fake_yahoo_bars(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    repository = ObservationRepository(database_path)
    seeder = YahooHistoricalSeeder(
        repository,
        history_fetcher=lambda _symbol, _limit: [
            HistoricalBar(
                start_at_utc=datetime(2026, 11, 17, 14, 30, tzinfo=UTC),
                open=Decimal("100"),
                high=Decimal("102"),
                low=Decimal("99"),
                close=Decimal("101"),
                volume=Decimal("500"),
            )
        ],
    )

    results = seeder.seed("aapl", limit=5)

    assert len(results) == 1
    record = results[0].observation
    assert record.is_complete is True
    assert record.symbol == "AAPL"
    assert '"record_kind":"historical_context"' in (record.raw_payload_json or "")


def test_websocket_sends_snapshot_status_and_live_candle_contract(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    repository = ObservationRepository(database_path)
    repository.persist(make_observation())
    app = create_app(
        Settings(
            database_path=database_path,
            frontend_origin="http://localhost:5173",
            enable_live_feed=False,
            seed_history=False,
        )
    )

    with TestClient(app) as client:
        dashboard: MarketDashboardSession = app.state.dashboard
        with client.websocket_connect("/ws/market/AAPL") as websocket:
            snapshot = websocket.receive_json()
            status = websocket.receive_json()
            asyncio.run(dashboard._on_tick(make_live_tick()))
            candle = websocket.receive_json()

    assert snapshot["type"] == "snapshot"
    assert snapshot["data_origin"] == "historical_context"
    assert snapshot["source_label"] == "Yahoo Finance via yfinance"
    assert snapshot["candles"][0]["received_at_utc"] == "2026-11-17T14:30:11Z"
    assert status["type"] == "feed_status"
    assert status["status"]["state"] == FeedState.CONNECTING.value
    assert status["status"]["last_source_time_utc"] is None
    assert status["status"]["last_receipt_time_utc"] is None
    assert candle["type"] == "candle"
    assert candle["data_origin"] == "live"
    assert candle["candle"]["source_time_utc"] == "2026-11-17T14:31:10Z"
    assert candle["candle"]["received_at_utc"] == "2026-11-17T14:31:11Z"
    assert candle["candle"]["is_complete"] is False


def test_forced_unavailable_mode_sends_status_without_claiming_live(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    ObservationRepository(database_path).persist(make_observation())
    app = create_app(
        Settings(
            database_path=database_path,
            frontend_origin="http://localhost:5173",
            enable_live_feed=False,
            seed_history=False,
            force_unavailable=True,
        )
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/market/AAPL") as websocket:
            snapshot = websocket.receive_json()
            status = websocket.receive_json()

    assert len(snapshot["candles"]) == 1
    assert status["status"]["state"] == FeedState.UNAVAILABLE.value
    assert "Forced unavailable-feed demonstration" in status["status"]["detail"]


def test_replay_websocket_reproduces_receipt_order_revisions_and_controls(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    repository = ObservationRepository(database_path)
    later_candle_received_first = make_observation().model_copy(
        update={
            "candle_start_at_utc": datetime(2026, 11, 17, 14, 31, tzinfo=UTC),
            "source_time_utc": datetime(2026, 11, 17, 14, 31, 10, tzinfo=UTC),
            "received_at_utc": datetime(2026, 11, 17, 14, 30, tzinfo=UTC),
            "close": Decimal("102"),
            "high": Decimal("102"),
            "raw_payload_json": '{"event":"first-arrival"}',
        }
    )
    earlier_candle_received_second = make_observation().model_copy(
        update={
            "received_at_utc": datetime(2026, 11, 17, 14, 30, 1, tzinfo=UTC),
            "raw_payload_json": '{"event":"second-arrival"}',
        }
    )
    correction_received_third = earlier_candle_received_second.model_copy(
        update={
            "received_at_utc": datetime(2026, 11, 17, 14, 30, 2, tzinfo=UTC),
            "close": Decimal("98"),
            "low": Decimal("98"),
            "is_complete": True,
            "raw_payload_json": '{"event":"late-correction"}',
        }
    )
    repository.persist(later_candle_received_first)
    repository.persist(earlier_candle_received_second)
    repository.persist(correction_received_third)
    app = create_app(
        Settings(
            database_path=database_path,
            frontend_origin="http://localhost:5173",
            enable_live_feed=False,
            seed_history=False,
        )
    )

    with TestClient(app) as client:
        with client.websocket_connect("/ws/replay/AAPL") as websocket:
            snapshot = websocket.receive_json()
            paused = websocket.receive_json()
            websocket.send_json({"type": "replay_control", "action": "start", "speed": 20})
            running = websocket.receive_json()
            first = websocket.receive_json()
            second = websocket.receive_json()
            third = websocket.receive_json()
            completed = websocket.receive_json()

            websocket.send_json({"type": "replay_control", "action": "reset"})
            reset_snapshot = websocket.receive_json()
            reset_status = websocket.receive_json()
            websocket.send_json({"type": "replay_control", "action": "pause"})
            paused_again = websocket.receive_json()

    assert snapshot == {
        "type": "replay_snapshot",
        "data_origin": "replay",
        "source_label": "Persisted SQLite observations",
        "symbol": "AAPL",
        "interval_seconds": 60,
        "candles": [],
    }
    assert paused["state"] == ReplayState.PAUSED.value
    assert paused["total"] == 3
    assert running["state"] == ReplayState.RUNNING.value
    assert running["speed"] == 20
    assert [first["candle"]["candle_start_at_utc"], second["candle"]["candle_start_at_utc"]] == [
        "2026-11-17T14:31:00Z",
        "2026-11-17T14:30:00Z",
    ]
    assert first["candle"]["received_at_utc"] == "2026-11-17T14:30:00Z"
    assert third["candle"]["revision"] == 2
    assert third["candle"]["is_complete"] is True
    assert completed["state"] == ReplayState.COMPLETED.value
    assert completed["cursor"] == 3
    assert reset_snapshot["type"] == "replay_snapshot"
    assert reset_status["state"] == ReplayState.PAUSED.value
    assert reset_status["cursor"] == 0
    assert paused_again["state"] == ReplayState.PAUSED.value
