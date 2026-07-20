from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str: ...

    @abstractmethod
    async def embedding(self, text: str, **kwargs: Any) -> list[float]: ...

    @abstractmethod
    async def reasoning(self, prompt: str, **kwargs: Any) -> str: ...

    @abstractmethod
    async def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Any: ...
