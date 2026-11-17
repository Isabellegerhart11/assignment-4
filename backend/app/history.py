"""Limited Yahoo historical context for the initial dashboard chart."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import yfinance as yf

from .market_data import YAHOO_FINANCE_SOURCE, _candle_start
from .models import ObservationInput, PersistResult, PersistenceAction
from .repository import ObservationRepository


@dataclass(frozen=True, slots=True)
class HistoricalBar:
    """One provider historical OHLCV row before persistence."""

    start_at_utc: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


HistoryFetcher = Callable[[str, int], Iterable[HistoricalBar]]


class YahooHistoricalSeeder:
    """Fetch and persist a small, explicitly historical set of one-minute bars."""

    def __init__(
        self,
        repository: ObservationRepository,
        *,
        history_fetcher: HistoryFetcher | None = None,
    ) -> None:
        self._repository = repository
        self._history_fetcher = history_fetcher or fetch_yahoo_history

    def seed(self, symbol: str, *, limit: int) -> list[PersistResult]:
        """Persist up to ``limit`` completed historical one-minute bars."""

        if limit < 1:
            return []
        received_at_utc = datetime.now(UTC)
        results: list[PersistResult] = []
        for bar in self._history_fetcher(symbol.upper(), limit):
            observation = ObservationInput(
                source=YAHOO_FINANCE_SOURCE,
                source_observation_id=(
                    f"{symbol.upper()}:historical:{int(bar.start_at_utc.timestamp())}"
                ),
                symbol=symbol,
                interval_seconds=60,
                candle_start_at_utc=bar.start_at_utc,
                source_time_utc=bar.start_at_utc,
                received_at_utc=received_at_utc,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                is_complete=True,
                raw_payload_json=json.dumps(
                    {
                        "record_kind": "historical_context",
                        "provider": "Yahoo Finance via yfinance",
                        "symbol": symbol.upper(),
                        "interval": "1m",
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            )
            result = self._repository.persist(observation)
            if result.action is not PersistenceAction.DUPLICATE:
                results.append(result)
        return results


def fetch_yahoo_history(symbol: str, limit: int) -> list[HistoricalBar]:
    """Get completed one-minute Yahoo bars, capped for a lightweight local seed."""

    history = yf.Ticker(symbol).history(
        period="1d",
        interval="1m",
        auto_adjust=False,
        actions=False,
        raise_errors=True,
    )
    if history.empty:
        return []

    current_candle_start = _candle_start(datetime.now(UTC), 60)
    bars: list[HistoricalBar] = []
    for index, row in history.tail(limit + 1).iterrows():
        timestamp = _as_utc_datetime(index)
        candle_start = _candle_start(timestamp, 60)
        if candle_start >= current_candle_start:
            continue
        try:
            bar = HistoricalBar(
                start_at_utc=candle_start,
                open=Decimal(str(row["Open"])),
                high=Decimal(str(row["High"])),
                low=Decimal(str(row["Low"])),
                close=Decimal(str(row["Close"])),
                volume=Decimal(str(row["Volume"])),
            )
        except (KeyError, InvalidOperation, TypeError, ValueError):
            continue
        if min(bar.open, bar.high, bar.low, bar.close) <= 0 or bar.volume < 0:
            continue
        bars.append(bar)
    return bars[-limit:]


def _as_utc_datetime(value: Any) -> datetime:
    """Normalize Pandas/Yahoo index values without making Pandas a public API."""

    candidate = value.to_pydatetime() if hasattr(value, "to_pydatetime") else value
    if not isinstance(candidate, datetime):
        raise TypeError("Yahoo historical index does not contain datetimes")
    if candidate.tzinfo is None:
        raise ValueError("Yahoo historical timestamp has no timezone")
    return candidate.astimezone(UTC)
