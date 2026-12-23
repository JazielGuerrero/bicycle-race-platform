import asyncio
import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, Protocol
from uuid import UUID


@dataclass(frozen=True)
class UserRegistered:
    identifier: UUID


class EventDispatcher(Protocol):
    def publish(self, event: object) -> None: ...


class InProcessDispatcher:
    def __init__(self):
        self.subscribers: dict[type, list[Callable[[object], Awaitable[None]]]] = {}
        self.tasks: set[asyncio.Task] = set()

    def subscribe(self, event_type, handler):
        self.subscribers.setdefault(event_type, []).append(handler)

    async def _deliver(self, handler, event):
        try:
            await handler(event)
        except Exception:
            logging.exception("Domain event subscriber failed")

    def publish(self, event):
        for handler in self.subscribers.get(type(event), []):
            task = asyncio.create_task(self._deliver(handler, event))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
