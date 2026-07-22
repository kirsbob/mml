from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseNotifier(ABC):
    """Abstract base for notification channels."""

    name: str = "base"

    @abstractmethod
    async def send(self, title: str, body: str, **kwargs: Any) -> bool:
        ...

    async def health_check(self) -> bool:
        return True
