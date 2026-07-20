from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.domain.schemas import AIOutputSchema


class AgentResult:
    def __init__(
        self,
        success: bool,
        data: Any = None,
        error: str | None = None,
        confidence: float = 1.0,
    ) -> None:
        self.success = success
        self.data = data
        self.error = error
        self.confidence = confidence

    def to_ai_output(self) -> AIOutputSchema:
        return AIOutputSchema(
            content=self.data,
            confidence=self.confidence,
            reason="" if self.success else (self.error or ""),
        )


class BaseAgent(ABC):
    def __init__(self, name: str, description: str) -> None:
        self.name = name
        self.description = description

    @abstractmethod
    async def process(self, data: dict[str, Any]) -> AgentResult:
        ...

    async def handle_event(self, event_data: dict[str, Any]) -> AgentResult:
        return await self.process(event_data)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name})"
