"""FastAPI application factory for the local market workstation backend."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Query, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from .database import initialize_database
from .dashboard import MarketDashboardSession
from .models import HealthResponse, ObservationRecord
from .replay import MarketReplaySession
from .repository import ObservationRepository
from .settings import Settings

SessionFactory = Callable[[ObservationRepository, Settings], MarketDashboardSession]


def create_app(
    settings: Settings | None = None,
    *,
    session_factory: SessionFactory | None = None,
) -> FastAPI:
    """Create the API with local-only CORS and database startup initialization."""

    active_settings = settings or Settings.from_environment()
    repository = ObservationRepository(active_settings.database_path)
    dashboard = (
        session_factory(repository, active_settings)
        if session_factory is not None
        else MarketDashboardSession(
            repository,
            symbol=active_settings.market_symbol,
            history_limit=active_settings.history_limit,
            seed_history=active_settings.seed_history,
            enable_live_feed=active_settings.enable_live_feed,
            force_unavailable=active_settings.force_unavailable,
        )
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        initialize_database(active_settings.database_path)
        await dashboard.start()
        app.state.dashboard = dashboard
        try:
            yield
        finally:
            await dashboard.stop()

    app = FastAPI(title=active_settings.application_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[active_settings.frontend_origin],
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["content-type"],
    )
    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get(
        "/api/observations/{symbol}",
        response_model=list[ObservationRecord],
        tags=["market-data"],
    )
    def observations(
        symbol: str,
        source: str = Query(default="yahoo-finance", min_length=1),
        interval_seconds: int = Query(default=60, gt=0),
    ) -> list[ObservationRecord]:
        """Retrieve every stored observation version in candle/revision audit order."""

        return repository.list_observations(
            source=source,
            symbol=symbol,
            interval_seconds=interval_seconds,
        )

    @app.websocket("/ws/market/{symbol}")
    async def market_dashboard(websocket: WebSocket, symbol: str) -> None:
        """Stream a persisted snapshot followed by live candles and feed status."""

        await dashboard.connect(websocket, symbol)

    @app.websocket("/ws/replay/{symbol}")
    async def market_replay(websocket: WebSocket, symbol: str) -> None:
        """Replay all persisted observation revisions for the requested symbol."""

        if symbol.upper() != active_settings.market_symbol:
            await websocket.close(
                code=1008,
                reason=f"Only {active_settings.market_symbol} is configured for this dashboard.",
            )
            return
        await MarketReplaySession(repository, symbol=symbol).connect(websocket)

    return app


app = create_app()
