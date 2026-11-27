"""A tiny in-process pub/sub bridge between the simulation and WebSockets."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Awaitable, Callable

Subscriber = Callable[[dict], Awaitable[None]]


class MessageBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[Subscriber]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def subscribe(self, programme_id: str, callback: Subscriber) -> None:
        async with self._lock:
            self._subscribers[programme_id].add(callback)

    async def unsubscribe(self, programme_id: str, callback: Subscriber) -> None:
        async with self._lock:
            self._subscribers[programme_id].discard(callback)

    async def publish(self, programme_id: str, payload: dict) -> None:
        for callback in list(self._subscribers.get(programme_id, set())):
            try:
                await callback(payload)
            except Exception:
                # A broken socket must never stop the simulation loop.
                continue


bus = MessageBus()
