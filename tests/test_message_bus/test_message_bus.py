from __future__ import annotations

import pytest

from src.message_bus.event import Event, EventType
from src.message_bus.message_bus import MessageBus


@pytest.mark.asyncio
async def test_publish_subscribe() -> None:
    bus = MessageBus()
    received = []

    async def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(EventType.MARKET_UPDATED, handler)
    event = Event(EventType.MARKET_UPDATED, {"index": "000001"})
    await bus.publish(event)

    assert len(received) == 1
    assert received[0].event_type == EventType.MARKET_UPDATED
    assert received[0].data == {"index": "000001"}


@pytest.mark.asyncio
async def test_multiple_subscribers() -> None:
    bus = MessageBus()
    results = []

    async def handler1(event: Event) -> None:
        results.append("h1")

    async def handler2(event: Event) -> None:
        results.append("h2")

    bus.subscribe(EventType.NEWS_UPDATED, handler1)
    bus.subscribe(EventType.NEWS_UPDATED, handler2)
    await bus.publish(Event(EventType.NEWS_UPDATED))

    assert len(results) == 2


@pytest.mark.asyncio
async def test_event_history() -> None:
    bus = MessageBus()
    await bus.publish(Event(EventType.MARKET_UPDATED))
    await bus.publish(Event(EventType.NEWS_UPDATED))

    assert len(bus.get_history()) == 2
    assert len(bus.get_history(EventType.MARKET_UPDATED)) == 1


@pytest.mark.asyncio
async def test_unsubscribe() -> None:
    bus = MessageBus()
    received = []

    async def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(EventType.RISK_WARNING, handler)
    bus.unsubscribe(EventType.RISK_WARNING, handler)
    await bus.publish(Event(EventType.RISK_WARNING))

    assert len(received) == 0
