from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class Plugin(ABC):
    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def health(self) -> dict[str, Any]: ...

    @abstractmethod
    async def fetch(self, **kwargs: Any) -> Any: ...

    @abstractmethod
    async def close(self) -> None: ...
