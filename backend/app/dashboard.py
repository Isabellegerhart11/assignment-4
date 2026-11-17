"""WebSocket session management for the local market dashboard."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder

from .history import YahooHistoricalSeeder
from .market_data import MarketIngestionService, YahooFinanceFeedAdapter, YAHOO_FINANCE_SOURCE
from .models import (
    DashboardCandleEvent,
    DashboardSnapshotEvent,
    DashboardStatusEvent,
    FeedState,
    FeedStatus,
    MarketTick,
)
from .repository import ObservationRepository

AdapterFactory = Callable[..., YahooFinanceFeedAdapter]


class MarketDashboardSession:
    """Own the single local feed and fan persisted updates out to browsers."""

    def __init__(
        self,
        repository: ObservationRepository,
        *,
        symbol: str = "AAPL",
        history_limit: int = 60,
        seed_history: bool = True,
        enable_live_feed: bool = True,
        force_unavailable: bool = False,
        historical_seeder: YahooHistoricalSeeder | None = None,
        adapter_factory: AdapterFactory | None = None,
    ) -> None:
        self.repository = repository
        self.symbol = symbol.upper()
        self.history_limit = history_limit
        self.seed_history = seed_history
        self.enable_live_feed = enable_live_feed
        self.force_unavailable = force_unavailable
        self._ingestion = MarketIngestionService(repository)
        self._historical_seeder = historical_seeder or YahooHistoricalSeeder(repository)
        self._adapter_factory = adapter_factory or YahooFinanceFeedAdapter
        self._clients: set[WebSocket] = set()
        self._stop_event = asyncio.Event()
        self._feed_task: asyncio.Task[None] | None = None
        self.status = FeedStatus(
            state=FeedState.CONNECTING,
            source=YAHOO_FINANCE_SOURCE,
            symbol=self.symbol,
            observed_at_utc=datetime.now(UTC),
        )
        self.seed_error: str | None = None

    async def start(self) -> None:
        """Seed limited history and then start the one shared live provider feed."""

        if self.seed_history:
            try:
                await asyncio.to_thread(
                    self._historical_seeder.seed,
                    self.symbol,
                    limit=self.history_limit,
                )
            except Exception as error:  # External history must not prevent live updates.
                self.seed_error = str(error)

        if self.force_unavailable:
            await self._on_status(
                FeedStatus(
                    state=FeedState.UNAVAILABLE,
                    source=YAHOO_FINANCE_SOURCE,
                    symbol=self.symbol,
                    observed_at_utc=datetime.now(UTC),
                    detail="Forced unavailable-feed demonstration (MARKET_FORCE_UNAVAILABLE=true).",
                )
            )
            return
        if not self.enable_live_feed:
            return

        adapter = self._adapter_factory(
            self.symbol,
            on_tick=self._on_tick,
            on_status=self._on_status,
        )
        self._feed_task = asyncio.create_task(adapter.run(self._stop_event))

    async def stop(self) -> None:
        """Stop the provider task when the local backend exits."""

        self._stop_event.set()
        if self._feed_task is not None:
            await self._feed_task

    async def connect(self, websocket: WebSocket, symbol: str) -> None:
        """Send a snapshot/status pair before streaming future updates."""

        if symbol.upper() != self.symbol:
            await websocket.close(code=1008, reason=f"Only {self.symbol} is configured for this dashboard.")
            return
        await websocket.accept()
        self._clients.add(websocket)
        try:
            await websocket.send_json(jsonable_encoder(self.snapshot_event()))
            await websocket.send_json(jsonable_encoder(DashboardStatusEvent(status=self.status)))
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            self._clients.discard(websocket)

    def snapshot_event(self) -> DashboardSnapshotEvent:
        """Return the latest persisted revision for every chart candle."""

        return DashboardSnapshotEvent(
            symbol=self.symbol,
            candles=self.repository.list_latest_observations(
                source=YAHOO_FINANCE_SOURCE,
                symbol=self.symbol,
                interval_seconds=60,
            ),
        )

    async def _on_tick(self, tick: MarketTick) -> None:
        for result in await asyncio.to_thread(self._ingestion.ingest_tick, tick):
            await self._broadcast(DashboardCandleEvent(candle=result.observation))

    async def _on_status(self, status: FeedStatus) -> None:
        self.status = status
        await self._broadcast(DashboardStatusEvent(status=status))

    async def _broadcast(self, event: DashboardCandleEvent | DashboardStatusEvent) -> None:
        payload = jsonable_encoder(event)
        disconnected: list[WebSocket] = []
        for client in tuple(self._clients):
            try:
                await client.send_json(payload)
            except (RuntimeError, WebSocketDisconnect):
                disconnected.append(client)
        for client in disconnected:
            self._clients.discard(client)
