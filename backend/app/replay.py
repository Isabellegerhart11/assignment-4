"""Receipt-time replay sessions for persisted market-observation revisions."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from .market_data import YAHOO_FINANCE_SOURCE
from .models import (
    ReplayCandleEvent,
    ReplayControl,
    ReplaySnapshotEvent,
    ReplayState,
    ReplayStatusEvent,
)
from .repository import ObservationRepository

ReplayEventSender = Callable[[object], Awaitable[None]]


class MarketReplaySession:
    """Play one stable receipt-ordered SQLite snapshot for one WebSocket client."""

    def __init__(
        self,
        repository: ObservationRepository,
        *,
        symbol: str,
        interval_seconds: int = 60,
        max_delay_seconds: float = 5.0,
    ) -> None:
        self.repository = repository
        self.symbol = symbol.upper()
        self.interval_seconds = interval_seconds
        self.max_delay_seconds = max_delay_seconds
        self.records = repository.list_replay_observations(
            source=YAHOO_FINANCE_SOURCE,
            symbol=self.symbol,
            interval_seconds=self.interval_seconds,
        )
        self.cursor = 0
        self.speed: int = 1
        self.state = ReplayState.PAUSED
        self._play_gate = asyncio.Event()
        self._play_task: asyncio.Task[None] | None = None
        self._send_lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        """Establish the replay contract and respond to playback commands."""

        await websocket.accept()

        async def send(event: object) -> None:
            async with self._send_lock:
                await websocket.send_json(jsonable_encoder(event))

        try:
            await send(self.snapshot_event())
            await send(self.status_event())
            while True:
                try:
                    control = ReplayControl.model_validate(await websocket.receive_json())
                except ValidationError:
                    await send(
                        self.status_event(
                            detail="Ignored an invalid replay control message; playback state is unchanged."
                        )
                    )
                    continue
                await self._handle_control(control, send)
        except WebSocketDisconnect:
            pass
        finally:
            await self._cancel_playback()

    def snapshot_event(self) -> ReplaySnapshotEvent:
        """Start a replay chart empty so historical playback is never live context."""

        return ReplaySnapshotEvent(symbol=self.symbol, interval_seconds=self.interval_seconds)

    def status_event(self, *, detail: str | None = None) -> ReplayStatusEvent:
        """Represent the independent replay mode without using a provider-feed state."""

        default_detail = {
            ReplayState.PAUSED: "Replay paused. Stored records are not live data.",
            ReplayState.RUNNING: "Replaying persisted observations in original receipt-time order.",
            ReplayState.COMPLETED: "Replay completed. Stored records are not live data.",
        }[self.state]
        return ReplayStatusEvent(
            state=self.state,
            symbol=self.symbol,
            speed=self.speed,
            cursor=self.cursor,
            total=len(self.records),
            detail=detail or default_detail,
        )

    async def _handle_control(self, control: ReplayControl, send: ReplayEventSender) -> None:
        if control.speed is not None:
            self.speed = control.speed

        if control.action == "pause":
            self._play_gate.clear()
            self.state = ReplayState.PAUSED
            await send(self.status_event())
            return

        if control.action == "reset":
            await self._cancel_playback()
            self.records = self.repository.list_replay_observations(
                source=YAHOO_FINANCE_SOURCE,
                symbol=self.symbol,
                interval_seconds=self.interval_seconds,
            )
            self.cursor = 0
            self.state = ReplayState.PAUSED
            self._play_gate.clear()
            await send(self.snapshot_event())
            await send(self.status_event(detail="Replay reset to the first stored observation."))
            return

        if self.cursor >= len(self.records):
            self.cursor = 0
            await send(self.snapshot_event())
        self.state = ReplayState.RUNNING
        self._play_gate.set()
        await send(self.status_event())
        if self._play_task is None or self._play_task.done():
            self._play_task = asyncio.create_task(self._play(send))

    async def _play(self, send: ReplayEventSender) -> None:
        try:
            while self.cursor < len(self.records):
                await self._play_gate.wait()
                if self.cursor > 0:
                    previous = self.records[self.cursor - 1]
                    current = self.records[self.cursor]
                    elapsed = max(
                        0.0,
                        (current.received_at_utc - previous.received_at_utc).total_seconds(),
                    )
                    await self._wait_while_playing(min(elapsed, self.max_delay_seconds) / self.speed)
                    await self._play_gate.wait()

                record = self.records[self.cursor]
                self.cursor += 1
                await send(ReplayCandleEvent(candle=record, sequence=self.cursor))

            self.state = ReplayState.COMPLETED
            await send(self.status_event())
        except asyncio.CancelledError:
            raise

    async def _wait_while_playing(self, seconds: float) -> None:
        """Keep a paused replay from silently consuming its original elapsed time."""

        remaining = seconds
        loop = asyncio.get_running_loop()
        while remaining > 0:
            await self._play_gate.wait()
            started = loop.time()
            await asyncio.sleep(min(remaining, 0.05))
            if self._play_gate.is_set():
                remaining -= loop.time() - started

    async def _cancel_playback(self) -> None:
        self._play_gate.clear()
        task = self._play_task
        self._play_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
