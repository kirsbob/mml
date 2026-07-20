from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable

from src.message_bus.event import Event, EventType

Handler = Callable[[Event], Any]


class MessageBus:
    def __init__(self) -> None:
        self._subscribers: dict[EventType, list[Handler]] = defaultdict(list)
        self._history: list[Event] = []

    def subscribe(self, event_type: EventType, handler: Handler) -> None:
        self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: EventType, handler: Handler) -> None:
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)

    async def publish(self, event: Event) -> None:
        self._history.append(event)
        handlers = self._subscribers.get(event.event_type, [])
        for handler in handlers:
            await handler(event)

    def get_history(self, event_type: EventType | None = None) -> list[Event]:
        if event_type:
            return [e for e in self._history if e.event_type == event_type]
        return self._history.copy()

    async def clear(self) -> None:
        self._history.clear()
        self._subscribers.clear()


_bus: MessageBus | None = None


def get_message_bus() -> MessageBus:
    global _bus
    if _bus is None:
        _bus = MessageBus()
    return _bus
