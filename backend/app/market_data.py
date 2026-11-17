"""Yahoo Finance normalization, candle aggregation, and feed supervision."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
from collections import deque
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import yfinance as yf

from .models import (
    FeedState,
    FeedStatus,
    MarketTick,
    ObservationInput,
    PersistResult,
)
from .repository import ObservationRepository

YAHOO_FINANCE_SOURCE = "yahoo-finance"

TickCallback = Callable[[MarketTick], Awaitable[None] | None]
StatusCallback = Callable[[FeedStatus], Awaitable[None] | None]


class YahooMessageNormalizer:
    """Convert decoded Yahoo Finance quote messages into typed price ticks."""

    def normalize(
        self,
        message: Mapping[str, Any],
        *,
        received_at_utc: datetime | None = None,
    ) -> MarketTick | None:
        """Return a normalized tick, or ``None`` when a message lacks quote essentials."""

        symbol_value = message.get("symbol") or message.get("id")
        if symbol_value is None or message.get("price") is None or message.get("time") is None:
            return None

        try:
            source_time_utc = _parse_yahoo_timestamp(message["time"])
            price = _decimal_or_none(message["price"])
        except (TypeError, ValueError, InvalidOperation):
            return None
        if price is None or price <= 0:
            return None

        raw_identifier = (
            message.get("message_id")
            or message.get("event_id")
            or message.get("guid")
            or message.get("id")
        )
        return MarketTick(
            source=YAHOO_FINANCE_SOURCE,
            source_observation_id=str(raw_identifier) if raw_identifier is not None else None,
            symbol=str(symbol_value),
            source_time_utc=source_time_utc,
            received_at_utc=received_at_utc or datetime.now(UTC),
            price=price,
            last_size=_decimal_or_none(message.get("last_size")),
            day_volume=_decimal_or_none(message.get("day_volume")),
            raw_payload_json=json.dumps(dict(message), default=str, separators=(",", ":"), sort_keys=True),
        )


@dataclass
class _CandleState:
    start_at_utc: datetime
    ticks: list[MarketTick] = field(default_factory=list)
    is_complete: bool = False


class OneMinuteCandleBuilder:
    """Create provisional one-minute candles and append a final revision on closure."""

    def __init__(self, *, interval_seconds: int = 60, seen_event_limit: int = 10_000) -> None:
        if interval_seconds != 60:
            raise ValueError("Part 4.1 uses one-minute (60 second) candles")
        self.interval_seconds = interval_seconds
        self._candles: dict[tuple[str, str, datetime], _CandleState] = {}
        self._latest_start_by_instrument: dict[tuple[str, str], datetime] = {}
        self._seen_event_fingerprints: set[str] = set()
        self._seen_event_order: deque[str] = deque(maxlen=seen_event_limit)

    def ingest(self, tick: MarketTick) -> list[ObservationInput]:
        """Return changed candles after incorporating one normalized tick."""

        fingerprint = _tick_fingerprint(tick)
        if fingerprint in self._seen_event_fingerprints:
            return []
        self._remember_event(fingerprint)

        candle_start = _candle_start(tick.source_time_utc, self.interval_seconds)
        instrument = (tick.source, tick.symbol)
        key = (*instrument, candle_start)
        state = self._candles.setdefault(key, _CandleState(start_at_utc=candle_start))
        state_was_complete = state.is_complete
        state.ticks.append(tick)

        previous_latest = self._latest_start_by_instrument.get(instrument)
        if previous_latest is None or candle_start > previous_latest:
            self._latest_start_by_instrument[instrument] = candle_start
        latest_start = self._latest_start_by_instrument[instrument]

        emissions: list[ObservationInput] = []
        for candidate_key, candidate in sorted(self._candles.items(), key=lambda item: item[0][2]):
            if candidate_key[:2] != instrument or candidate.start_at_utc >= latest_start:
                continue
            if not candidate.is_complete:
                candidate.is_complete = True
                emissions.append(self._observation_for(candidate))

        if state.is_complete and state_was_complete:
            # A newly received tick for a closed interval is an out-of-order
            # correction. Emit another immutable final revision.
            emissions.append(self._observation_for(state))
        elif not state.is_complete:
            emissions.append(self._observation_for(state))
        return emissions

    def _remember_event(self, fingerprint: str) -> None:
        if len(self._seen_event_order) == self._seen_event_order.maxlen:
            expired = self._seen_event_order.popleft()
            self._seen_event_fingerprints.discard(expired)
        self._seen_event_order.append(fingerprint)
        self._seen_event_fingerprints.add(fingerprint)

    def _observation_for(self, state: _CandleState) -> ObservationInput:
        ordered_ticks = sorted(
            state.ticks,
            key=lambda tick: (tick.source_time_utc, tick.received_at_utc, tick.raw_payload_json),
        )
        closing_tick = ordered_ticks[-1]
        prices = [tick.price for tick in ordered_ticks]
        return ObservationInput(
            source=closing_tick.source,
            source_observation_id=closing_tick.source_observation_id,
            symbol=closing_tick.symbol,
            interval_seconds=self.interval_seconds,
            candle_start_at_utc=state.start_at_utc,
            source_time_utc=closing_tick.source_time_utc,
            received_at_utc=max(tick.received_at_utc for tick in ordered_ticks),
            open=ordered_ticks[0].price,
            high=max(prices),
            low=min(prices),
            close=closing_tick.price,
            volume=_candle_volume(ordered_ticks),
            is_complete=state.is_complete,
            raw_payload_json=closing_tick.raw_payload_json,
        )


class MarketIngestionService:
    """Persist normalized ticks as append-only candle observations."""

    def __init__(
        self,
        repository: ObservationRepository,
        *,
        normalizer: YahooMessageNormalizer | None = None,
        candle_builder: OneMinuteCandleBuilder | None = None,
    ) -> None:
        self._repository = repository
        self._normalizer = normalizer or YahooMessageNormalizer()
        self._candle_builder = candle_builder or OneMinuteCandleBuilder()

    def ingest_yahoo_message(
        self,
        message: Mapping[str, Any],
        *,
        received_at_utc: datetime | None = None,
    ) -> list[PersistResult]:
        """Normalize and persist a decoded Yahoo quote message."""

        tick = self._normalizer.normalize(message, received_at_utc=received_at_utc)
        return self.ingest_tick(tick) if tick is not None else []

    def ingest_tick(self, tick: MarketTick) -> list[PersistResult]:
        """Persist every changed provisional or complete candle emitted for a tick."""

        return [self._repository.persist(observation) for observation in self._candle_builder.ingest(tick)]


class YahooFinanceFeedAdapter:
    """Maintain one Yahoo Finance ``AsyncWebSocket`` subscription with feed status."""

    def __init__(
        self,
        symbol: str,
        *,
        on_tick: TickCallback,
        on_status: StatusCallback | None = None,
        normalizer: YahooMessageNormalizer | None = None,
        websocket_factory: Callable[..., Any] | None = None,
        stale_after_seconds: float = 20.0,
        reconnect_delay_seconds: float = 3.0,
        max_reconnect_attempts: int = 3,
    ) -> None:
        if stale_after_seconds <= 0 or reconnect_delay_seconds < 0 or max_reconnect_attempts < 1:
            raise ValueError("feed timing and reconnect settings must be positive")
        self.symbol = symbol.upper()
        self._on_tick = on_tick
        self._on_status = on_status
        self._normalizer = normalizer or YahooMessageNormalizer()
        self._websocket_factory = websocket_factory or yf.AsyncWebSocket
        self._stale_after_seconds = stale_after_seconds
        self._reconnect_delay_seconds = reconnect_delay_seconds
        self._max_reconnect_attempts = max_reconnect_attempts
        self.status = FeedStatus(
            state=FeedState.CONNECTING,
            source=YAHOO_FINANCE_SOURCE,
            symbol=self.symbol,
            observed_at_utc=datetime.now(UTC),
        )

    async def run(self, stop_event: asyncio.Event) -> None:
        """Stream until stopped or reconnection attempts have been exhausted."""

        reconnect_attempt = 0
        while not stop_event.is_set():
            await self._publish_status(FeedState.CONNECTING, reconnect_attempt=reconnect_attempt)
            listener_task: asyncio.Task[None] | None = None
            stop_task: asyncio.Task[bool] | None = None
            try:
                async with self._websocket_factory(verbose=False) as socket:
                    await socket.subscribe([self.symbol])

                    async def handle_message(message: Mapping[str, Any]) -> None:
                        tick = self._normalizer.normalize(message)
                        if tick is None:
                            return
                        await self._publish_status(
                            FeedState.LIVE,
                            last_source_time_utc=tick.source_time_utc,
                            last_receipt_time_utc=tick.received_at_utc,
                            reconnect_attempt=reconnect_attempt,
                        )
                        await _call_maybe_async(self._on_tick, tick)

                    listener_task = asyncio.create_task(socket.listen(handle_message))
                    stop_task = asyncio.create_task(stop_event.wait())
                    while True:
                        done, _ = await asyncio.wait(
                            {listener_task, stop_task},
                            timeout=self._stale_after_seconds,
                            return_when=asyncio.FIRST_COMPLETED,
                        )
                        if stop_task in done:
                            return
                        if listener_task in done:
                            error = listener_task.exception()
                            if error is None:
                                raise ConnectionError("Yahoo Finance listener ended unexpectedly")
                            raise error
                        if self.status.state is not FeedState.STALE:
                            await self._publish_status(
                                FeedState.STALE,
                                detail="No valid Yahoo Finance quote arrived before the stale timeout.",
                                reconnect_attempt=reconnect_attempt,
                            )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                reconnect_attempt += 1
                if reconnect_attempt >= self._max_reconnect_attempts:
                    await self._publish_status(
                        FeedState.UNAVAILABLE,
                        detail=str(error),
                        reconnect_attempt=reconnect_attempt,
                    )
                    return
                await self._publish_status(
                    FeedState.RECONNECTING,
                    detail=str(error),
                    reconnect_attempt=reconnect_attempt,
                )
                await asyncio.sleep(self._reconnect_delay_seconds)
            finally:
                for task in (listener_task, stop_task):
                    if task is not None and not task.done():
                        task.cancel()
                await asyncio.gather(
                    *(task for task in (listener_task, stop_task) if task is not None),
                    return_exceptions=True,
                )

    async def _publish_status(
        self,
        state: FeedState,
        *,
        last_source_time_utc: datetime | None = None,
        last_receipt_time_utc: datetime | None = None,
        reconnect_attempt: int = 0,
        detail: str | None = None,
    ) -> None:
        self.status = FeedStatus(
            state=state,
            source=YAHOO_FINANCE_SOURCE,
            symbol=self.symbol,
            observed_at_utc=datetime.now(UTC),
            last_source_time_utc=last_source_time_utc or self.status.last_source_time_utc,
            last_receipt_time_utc=last_receipt_time_utc or self.status.last_receipt_time_utc,
            reconnect_attempt=reconnect_attempt,
            detail=detail,
        )
        if self._on_status is not None:
            await _call_maybe_async(self._on_status, self.status)


async def _call_maybe_async(callback: Callable[..., Any], *args: Any) -> None:
    result = callback(*args)
    if inspect.isawaitable(result):
        await result


def _parse_yahoo_timestamp(value: object) -> datetime:
    """Parse Yahoo's epoch timestamp, observed in milliseconds in the live feed."""

    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("Yahoo timestamp has no timezone")
        return value.astimezone(UTC)
    numeric = Decimal(str(value))
    magnitude = abs(numeric)
    if magnitude >= Decimal("100000000000000"):
        numeric /= Decimal("1000000")
    elif magnitude >= Decimal("100000000000"):
        numeric /= Decimal("1000")
    return datetime.fromtimestamp(float(numeric), tz=UTC)


def _decimal_or_none(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    return Decimal(str(value))


def _candle_start(timestamp: datetime, interval_seconds: int) -> datetime:
    epoch_seconds = int(timestamp.timestamp())
    return datetime.fromtimestamp(epoch_seconds - (epoch_seconds % interval_seconds), tz=UTC)


def _tick_fingerprint(tick: MarketTick) -> str:
    content = {
        "source": tick.source,
        "symbol": tick.symbol,
        "source_observation_id": tick.source_observation_id,
        "source_time_utc": tick.source_time_utc.isoformat(),
        "price": str(tick.price),
        "last_size": str(tick.last_size) if tick.last_size is not None else None,
        "day_volume": str(tick.day_volume) if tick.day_volume is not None else None,
        "raw_payload_json": tick.raw_payload_json,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _candle_volume(ticks: list[MarketTick]) -> Decimal:
    trade_sizes = [tick.last_size for tick in ticks if tick.last_size is not None]
    if trade_sizes:
        return sum(trade_sizes, start=Decimal("0"))
    cumulative_volumes = [tick.day_volume for tick in ticks if tick.day_volume is not None]
    if len(cumulative_volumes) < 2:
        return Decimal("0")
    return max(Decimal("0"), max(cumulative_volumes) - min(cumulative_volumes))
