from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.database import initialize_database
from app.models import ObservationInput, PersistenceAction
from app.repository import ObservationRepository


def make_observation(
    *,
    candle_start: datetime,
    received_at: datetime | None = None,
    close: str = "101.25",
    high: str = "102.00",
    is_complete: bool = False,
) -> ObservationInput:
    return ObservationInput(
        source="yahoo-finance",
        source_observation_id=None,
        symbol="aapl",
        interval_seconds=60,
        candle_start_at_utc=candle_start,
        source_time_utc=candle_start + timedelta(seconds=10),
        received_at_utc=received_at or candle_start + timedelta(seconds=11),
        open=Decimal("100.00"),
        high=Decimal(high),
        low=Decimal("99.75"),
        close=Decimal(close),
        volume=Decimal("1200"),
        is_complete=is_complete,
    )


def repository_for(tmp_path: Path) -> ObservationRepository:
    database_path = tmp_path / "market.db"
    initialize_database(database_path)
    return ObservationRepository(database_path)


def test_duplicate_observation_is_not_inserted_twice(tmp_path: Path) -> None:
    repository = repository_for(tmp_path)
    candle_start = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)
    first = repository.persist(make_observation(candle_start=candle_start))
    duplicate = repository.persist(
        make_observation(candle_start=candle_start, received_at=candle_start + timedelta(seconds=25))
    )

    stored = repository.list_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert first.action is PersistenceAction.INSERTED
    assert duplicate.action is PersistenceAction.DUPLICATE
    assert duplicate.observation.observation_id == first.observation.observation_id
    assert len(stored) == 1
    assert stored[0].revision == 1


def test_changed_candle_appends_a_revision(tmp_path: Path) -> None:
    repository = repository_for(tmp_path)
    candle_start = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)
    original = repository.persist(make_observation(candle_start=candle_start))
    revision = repository.persist(
        make_observation(
            candle_start=candle_start,
            close="101.75",
            high="102.25",
            is_complete=True,
        )
    )

    stored = repository.list_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert original.action is PersistenceAction.INSERTED
    assert revision.action is PersistenceAction.REVISED
    assert revision.observation.revision == 2
    assert revision.observation.is_complete is True
    assert [record.revision for record in stored] == [1, 2]
    assert stored[0].close == Decimal("101.25")
    assert stored[1].close == Decimal("101.75")


def test_out_of_order_observations_are_retrieved_in_candle_order(tmp_path: Path) -> None:
    repository = repository_for(tmp_path)
    later = datetime(2026, 11, 17, 14, 31, tzinfo=UTC)
    earlier = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)
    repository.persist(make_observation(candle_start=later))
    repository.persist(make_observation(candle_start=earlier))

    stored = repository.list_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert [record.candle_start_at_utc for record in stored] == [earlier, later]


def test_replay_observations_use_receipt_time_not_candle_time(tmp_path: Path) -> None:
    repository = repository_for(tmp_path)
    later = datetime(2026, 11, 17, 14, 31, tzinfo=UTC)
    earlier = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)
    repository.persist(make_observation(candle_start=later, received_at=earlier))
    repository.persist(
        make_observation(candle_start=earlier, received_at=earlier + timedelta(seconds=1))
    )

    records = repository.list_replay_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert [record.candle_start_at_utc for record in records] == [later, earlier]


def test_dashboard_query_returns_only_the_latest_revision_per_candle(tmp_path: Path) -> None:
    repository = repository_for(tmp_path)
    earlier = datetime(2026, 11, 17, 14, 30, tzinfo=UTC)
    later = datetime(2026, 11, 17, 14, 31, tzinfo=UTC)
    repository.persist(make_observation(candle_start=earlier))
    repository.persist(
        make_observation(candle_start=earlier, close="101.75", high="102.25", is_complete=True)
    )
    repository.persist(make_observation(candle_start=later, close="102.00"))

    latest = repository.list_latest_observations(
        source="yahoo-finance", symbol="AAPL", interval_seconds=60
    )

    assert [(record.candle_start_at_utc, record.revision, record.close) for record in latest] == [
        (earlier, 2, Decimal("101.75")),
        (later, 1, Decimal("102.00")),
    ]
