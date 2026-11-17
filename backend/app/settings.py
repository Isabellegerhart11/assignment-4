"""Application settings loaded from local environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def project_root() -> Path:
    """Return the repository root regardless of the process working directory."""

    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings for the local backend."""

    database_path: Path
    frontend_origin: str
    application_name: str = "Market Workstation API"

    @classmethod
    def from_environment(cls) -> "Settings":
        root = project_root()
        configured_database = os.getenv("MARKET_DB_PATH")
        database_path = (
            Path(configured_database).expanduser()
            if configured_database
            else root / "data" / "market.db"
        )
        if not database_path.is_absolute():
            database_path = root / database_path

        return cls(
            database_path=database_path,
            frontend_origin=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"),
        )
