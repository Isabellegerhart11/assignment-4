import asyncio
from pathlib import Path

import httpx

from app.database import initialize_database
from app.main import create_app
from app.models import ObservationInput
from app.repository import ObservationRepository
from app.settings import Settings


def test_health_initializes_database_and_allows_only_local_frontend(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    app = create_app(
        Settings(database_path=database_path, frontend_origin="http://localhost:5173")
    )

    async def exercise_application() -> tuple[httpx.Response, httpx.Response, httpx.Response]:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                health_response = await client.get("/health")
                allowed_preflight = await client.options(
                    "/health",
                    headers={
                        "Origin": "http://localhost:5173",
                        "Access-Control-Request-Method": "GET",
                    },
                )
                blocked_preflight = await client.options(
                    "/health",
                    headers={
                        "Origin": "http://not-local.example",
                        "Access-Control-Request-Method": "GET",
                    },
                )
        return health_response, allowed_preflight, blocked_preflight

    health_response, allowed_preflight, blocked_preflight = asyncio.run(exercise_application())

    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok", "database": "ready"}
    assert database_path.exists()
    assert allowed_preflight.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in blocked_preflight.headers


def test_observation_endpoint_returns_chronological_persisted_versions(tmp_path: Path) -> None:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    repository = ObservationRepository(database_path)
    earlier = ObservationInput(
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
        is_complete=False,
    )
    later = ObservationInput.model_validate(
        {
            **earlier.model_dump(),
            "candle_start_at_utc": "2026-11-17T14:31:00Z",
            "source_time_utc": "2026-11-17T14:31:10Z",
            "received_at_utc": "2026-11-17T14:31:11Z",
            "high": "102",
            "close": "102",
        }
    )
    repository.persist(later)
    repository.persist(earlier)
    app = create_app(Settings(database_path=database_path, frontend_origin="http://localhost:5173"))

    async def request_observations() -> httpx.Response:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                return await client.get("/api/observations/aapl")

    response = asyncio.run(request_observations())

    assert response.status_code == 200
    assert [item["candle_start_at_utc"] for item in response.json()] == [
        "2026-11-17T14:30:00Z",
        "2026-11-17T14:31:00Z",
    ]
    assert all(item["symbol"] == "AAPL" for item in response.json())
