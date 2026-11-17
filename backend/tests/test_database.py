from pathlib import Path

from app.database import database_connection, initialize_database


def test_initialize_database_creates_idempotent_schema(tmp_path: Path) -> None:
    database_path = tmp_path / "nested" / "market.db"

    initialize_database(database_path)
    initialize_database(database_path)

    assert database_path.exists()
    with database_connection(database_path) as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        indexes = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            ).fetchall()
        }

    assert "market_observations" in tables
    assert "idx_market_observations_replay" in indexes
