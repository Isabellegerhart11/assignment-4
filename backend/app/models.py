"""Typed API and persistence models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class FeedState(str, Enum):
    """States reported by the market-data feed adapter."""

    CONNECTING = "connecting"
    LIVE = "live"
    STALE = "stale"
    RECONNECTING = "reconnecting"
    UNAVAILABLE = "unavailable"
    REPLAY = "replay"


class FeedStatus(BaseModel):
    """Current health of one provider subscription."""

    state: FeedState
    source: str
    symbol: str
    observed_at_utc: datetime
    last_source_time_utc: datetime | None = None
    last_receipt_time_utc: datetime | None = None
    reconnect_attempt: int = Field(default=0, ge=0)
    detail: str | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @field_validator("observed_at_utc", "last_source_time_utc", "last_receipt_time_utc")
    @classmethod
    def require_utc_aware_time(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        return value.astimezone(UTC)


class HealthResponse(BaseModel):
    """Response returned by the local health endpoint."""

    status: str = "ok"
    database: str = "ready"


class MarketTick(BaseModel):
    """A normalized Yahoo Finance price update before candle aggregation."""

    model_config = ConfigDict(str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=100)
    source_observation_id: str | None = Field(default=None, max_length=255)
    symbol: str = Field(min_length=1, max_length=32)
    source_time_utc: datetime
    received_at_utc: datetime
    price: Decimal = Field(gt=0)
    last_size: Decimal | None = Field(default=None, ge=0)
    day_volume: Decimal | None = Field(default=None, ge=0)
    raw_payload_json: str

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @field_validator("source_time_utc", "received_at_utc")
    @classmethod
    def require_utc_aware_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        return value.astimezone(UTC)


class ObservationInput(BaseModel):
    """A normalized candle observation before it is persisted."""

    model_config = ConfigDict(str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=100)
    source_observation_id: str | None = Field(default=None, max_length=255)
    symbol: str = Field(min_length=1, max_length=32)
    interval_seconds: int = Field(gt=0)
    candle_start_at_utc: datetime
    source_time_utc: datetime | None = None
    received_at_utc: datetime
    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)
    volume: Decimal = Field(ge=0)
    is_complete: bool
    raw_payload_json: str | None = None

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @field_validator("candle_start_at_utc", "source_time_utc", "received_at_utc")
    @classmethod
    def require_utc_aware_time(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_ohlc_bounds(self) -> "ObservationInput":
        if self.high < max(self.open, self.close):
            raise ValueError("high must be at least open and close")
        if self.low > min(self.open, self.close):
            raise ValueError("low must be at most open and close")
        if self.low > self.high:
            raise ValueError("low cannot exceed high")
        return self


class ObservationRecord(ObservationInput):
    """An immutable persisted version of an observation."""

    observation_id: UUID
    revision: int = Field(gt=0)
    payload_hash: str = Field(min_length=64, max_length=64)
    created_at_utc: datetime


class PersistenceAction(str, Enum):
    INSERTED = "inserted"
    DUPLICATE = "duplicate"
    REVISED = "revised"


class PersistResult(BaseModel):
    """Repository outcome for a single normalized observation."""

    action: PersistenceAction
    observation: ObservationRecord


class DashboardSnapshotEvent(BaseModel):
    """Persisted chart context sent first to a connected dashboard."""

    type: Literal["snapshot"] = "snapshot"
    data_origin: Literal["historical_context"] = "historical_context"
    source_label: str = "Yahoo Finance via yfinance"
    symbol: str
    interval_seconds: int = 60
    candles: list[ObservationRecord]


class DashboardCandleEvent(BaseModel):
    """A newly persisted live candle or immutable correction revision."""

    type: Literal["candle"] = "candle"
    data_origin: Literal["live"] = "live"
    candle: ObservationRecord


class DashboardStatusEvent(BaseModel):
    """A feed-status transition sent to dashboard clients."""

    type: Literal["feed_status"] = "feed_status"
    status: FeedStatus


class ReplayState(str, Enum):
    """Playback state for a single browser replay session."""

    PAUSED = "paused"
    RUNNING = "running"
    COMPLETED = "completed"


class ReplayControl(BaseModel):
    """A browser command for an independent persisted-observation replay."""

    type: Literal["replay_control"] = "replay_control"
    action: Literal["start", "pause", "reset"]
    speed: Literal[1, 5, 20] | None = None


class ReplaySnapshotEvent(BaseModel):
    """First replay event; it establishes a deliberately empty playback view."""

    type: Literal["replay_snapshot"] = "replay_snapshot"
    data_origin: Literal["replay"] = "replay"
    source_label: str = "Persisted SQLite observations"
    symbol: str
    interval_seconds: int = 60
    candles: list[ObservationRecord] = Field(default_factory=list)


class ReplayCandleEvent(BaseModel):
    """One original observation revision emitted in receipt-time order."""

    type: Literal["replay_candle"] = "replay_candle"
    data_origin: Literal["replay"] = "replay"
    candle: ObservationRecord
    sequence: int = Field(ge=1)


class ReplayStatusEvent(BaseModel):
    """Progress and state information for the persisted replay."""

    type: Literal["replay_status"] = "replay_status"
    data_origin: Literal["replay"] = "replay"
    state: ReplayState
    symbol: str
    speed: Literal[1, 5, 20]
    cursor: int = Field(ge=0)
    total: int = Field(ge=0)
    detail: str | None = None
