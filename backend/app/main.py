"""FastAPI application factory for the local market workstation backend."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import initialize_database
from .models import HealthResponse
from .settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create the API with local-only CORS and database startup initialization."""

    active_settings = settings or Settings.from_environment()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        initialize_database(active_settings.database_path)
        yield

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

    return app


app = create_app()
