import asyncio
from pathlib import Path

import httpx

from app.main import create_app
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
