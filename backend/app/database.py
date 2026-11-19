"""SQLite initialization and connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS market_observations (
    observation_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_observation_id TEXT,
    symbol TEXT NOT NULL,
    interval_seconds INTEGER NOT NULL CHECK (interval_seconds > 0),
    candle_start_at_utc TEXT NOT NULL,
    source_time_utc TEXT,
    received_at_utc TEXT NOT NULL,
    open TEXT NOT NULL,
    high TEXT NOT NULL,
    low TEXT NOT NULL,
    close TEXT NOT NULL,
    volume TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    is_complete INTEGER NOT NULL CHECK (is_complete IN (0, 1)),
    payload_hash TEXT NOT NULL,
    raw_payload_json TEXT,
    created_at_utc TEXT NOT NULL,
    UNIQUE (source, symbol, interval_seconds, candle_start_at_utc, revision),
    UNIQUE (source, symbol, interval_seconds, candle_start_at_utc, payload_hash)
);

CREATE INDEX IF NOT EXISTS idx_market_observations_replay
ON market_observations (source, symbol, interval_seconds, candle_start_at_utc, revision);

CREATE INDEX IF NOT EXISTS idx_market_observations_receipt_order
ON market_observations (source, symbol, interval_seconds, received_at_utc, created_at_utc, observation_id);
"""


def initialize_database(database_path: Path) -> None:
    """Create the local SQLite schema if it does not already exist."""

    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.executescript(SCHEMA_SQL)


@contextmanager
def database_connection(database_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and commit on successful exit."""

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
