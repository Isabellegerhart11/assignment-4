"""Append-only SQLite persistence for normalized market observations."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from .database import database_connection
from .models import ObservationInput, ObservationRecord, PersistResult, PersistenceAction


class ObservationRepository:
    """Persist logical candles while retaining every non-duplicate revision."""

    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    def persist(self, observation: ObservationInput) -> PersistResult:
        """Insert an observation, suppress a duplicate, or append a revision."""

        payload_hash = self._payload_hash(observation)
        identity = self._identity_values(observation)

        with database_connection(self._database_path) as connection:
            duplicate = connection.execute(
                """
                SELECT * FROM market_observations
                WHERE source = ? AND symbol = ? AND interval_seconds = ?
                    AND candle_start_at_utc = ? AND payload_hash = ?
                """,
                (*identity, payload_hash),
            ).fetchone()
            if duplicate is not None:
                return PersistResult(
                    action=PersistenceAction.DUPLICATE,
                    observation=self._record_from_row(duplicate),
                )

            previous_revision = connection.execute(
                """
                SELECT COALESCE(MAX(revision), 0) AS revision
                FROM market_observations
                WHERE source = ? AND symbol = ? AND interval_seconds = ?
                    AND candle_start_at_utc = ?
                """,
                identity,
            ).fetchone()["revision"]
            revision = int(previous_revision) + 1
            record = ObservationRecord(
                **observation.model_dump(),
                observation_id=uuid4(),
                revision=revision,
                payload_hash=payload_hash,
                created_at_utc=datetime.now(UTC),
            )
            connection.execute(
                """
                INSERT INTO market_observations (
                    observation_id, source, source_observation_id, symbol, interval_seconds,
                    candle_start_at_utc, source_time_utc, received_at_utc,
                    open, high, low, close, volume, revision, is_complete,
                    payload_hash, raw_payload_json, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._record_values(record),
            )

        action = PersistenceAction.INSERTED if revision == 1 else PersistenceAction.REVISED
        return PersistResult(action=action, observation=record)

    def list_observations(
        self,
        *,
        source: str,
        symbol: str,
        interval_seconds: int,
    ) -> list[ObservationRecord]:
        """Return all revisions in deterministic replay order."""

        with database_connection(self._database_path) as connection:
            rows = connection.execute(
                """
                SELECT * FROM market_observations
                WHERE source = ? AND symbol = ? AND interval_seconds = ?
                ORDER BY candle_start_at_utc ASC, revision ASC
                """,
                (source, symbol.upper(), interval_seconds),
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def list_replay_observations(
        self,
        *,
        source: str,
        symbol: str,
        interval_seconds: int,
    ) -> list[ObservationRecord]:
        """Return every immutable observation in original receipt-time order.

        Receipt time, rather than candle time, is the sequence the local backend
        observed.  The stable follow-up fields make equal receipt times
        deterministic while preserving revisions and out-of-order arrivals.
        """

        with database_connection(self._database_path) as connection:
            rows = connection.execute(
                """
                SELECT * FROM market_observations
                WHERE source = ? AND symbol = ? AND interval_seconds = ?
                ORDER BY received_at_utc ASC, created_at_utc ASC, observation_id ASC
                """,
                (source, symbol.upper(), interval_seconds),
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def list_latest_observations(
        self,
        *,
        source: str,
        symbol: str,
        interval_seconds: int,
    ) -> list[ObservationRecord]:
        """Return the newest revision for each candle in chronological chart order."""

        with database_connection(self._database_path) as connection:
            rows = connection.execute(
                """
                SELECT observation.*
                FROM market_observations AS observation
                INNER JOIN (
                    SELECT candle_start_at_utc, MAX(revision) AS latest_revision
                    FROM market_observations
                    WHERE source = ? AND symbol = ? AND interval_seconds = ?
                    GROUP BY candle_start_at_utc
                ) AS latest
                    ON observation.candle_start_at_utc = latest.candle_start_at_utc
                    AND observation.revision = latest.latest_revision
                WHERE observation.source = ? AND observation.symbol = ?
                    AND observation.interval_seconds = ?
                ORDER BY observation.candle_start_at_utc ASC
                """,
                (
                    source,
                    symbol.upper(),
                    interval_seconds,
                    source,
                    symbol.upper(),
                    interval_seconds,
                ),
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    @staticmethod
    def _identity_values(observation: ObservationInput) -> tuple[str, str, int, str]:
        return (
            observation.source,
            observation.symbol,
            observation.interval_seconds,
            _serialize_timestamp(observation.candle_start_at_utc),
        )

    @staticmethod
    def _payload_hash(observation: ObservationInput) -> str:
        """Hash normalized source content but exclude local receipt metadata."""

        payload = observation.model_dump(mode="json", exclude={"received_at_utc", "raw_payload_json"})
        canonical_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    @staticmethod
    def _record_values(record: ObservationRecord) -> tuple[object, ...]:
        return (
            str(record.observation_id),
            record.source,
            record.source_observation_id,
            record.symbol,
            record.interval_seconds,
            _serialize_timestamp(record.candle_start_at_utc),
            _serialize_timestamp(record.source_time_utc) if record.source_time_utc else None,
            _serialize_timestamp(record.received_at_utc),
            str(record.open),
            str(record.high),
            str(record.low),
            str(record.close),
            str(record.volume),
            record.revision,
            int(record.is_complete),
            record.payload_hash,
            record.raw_payload_json,
            _serialize_timestamp(record.created_at_utc),
        )

    @staticmethod
    def _record_from_row(row: object) -> ObservationRecord:
        values = row  # sqlite3.Row supports keyed access but has no dedicated static type.
        return ObservationRecord(
            observation_id=UUID(values["observation_id"]),
            source=values["source"],
            source_observation_id=values["source_observation_id"],
            symbol=values["symbol"],
            interval_seconds=values["interval_seconds"],
            candle_start_at_utc=_parse_timestamp(values["candle_start_at_utc"]),
            source_time_utc=(
                _parse_timestamp(values["source_time_utc"])
                if values["source_time_utc"] is not None
                else None
            ),
            received_at_utc=_parse_timestamp(values["received_at_utc"]),
            open=Decimal(values["open"]),
            high=Decimal(values["high"]),
            low=Decimal(values["low"]),
            close=Decimal(values["close"]),
            volume=Decimal(values["volume"]),
            revision=values["revision"],
            is_complete=bool(values["is_complete"]),
            payload_hash=values["payload_hash"],
            raw_payload_json=values["raw_payload_json"],
            created_at_utc=_parse_timestamp(values["created_at_utc"]),
        )


def _serialize_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
