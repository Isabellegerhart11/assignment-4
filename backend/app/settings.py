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
    market_symbol: str = "AAPL"
    history_limit: int = 60
    seed_history: bool = False
    enable_live_feed: bool = False
    force_unavailable: bool = False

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
            market_symbol=os.getenv("MARKET_SYMBOL", "AAPL").upper(),
            history_limit=int(os.getenv("MARKET_HISTORY_LIMIT", "60")),
            seed_history=_environment_flag("MARKET_SEED_HISTORY", default=True),
            enable_live_feed=_environment_flag("MARKET_ENABLE_LIVE_FEED", default=True),
            force_unavailable=_environment_flag("MARKET_FORCE_UNAVAILABLE", default=False),
        )


def _environment_flag(name: str, *, default: bool) -> bool:
    """Read an explicit local boolean without accepting ambiguous values."""

    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}
