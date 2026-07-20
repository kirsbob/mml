from __future__ import annotations

from typing import Any

from openai import AsyncOpenAI

from src.core.config import settings
from src.llm.base import LLMProvider


class OpenAIProvider(LLMProvider):
    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.model = settings.openai_model

    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        response = await self.client.chat.completions.create(
            model=kwargs.get("model", self.model),
            messages=messages,
            temperature=kwargs.get("temperature", 0.7),
        )
        return response.choices[0].message.content or ""

    async def embedding(self, text: str, **kwargs: Any) -> list[float]:
        response = await self.client.embeddings.create(
            model=kwargs.get("model", "text-embedding-3-small"),
            input=text,
        )
        return response.data[0].embedding

    async def reasoning(self, prompt: str, **kwargs: Any) -> str:
        messages = [{"role": "user", "content": prompt}]
        return await self.chat(messages, **kwargs)

    async def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Any:
        return await self.client.chat.completions.create(
            model=kwargs.get("model", self.model),
            messages=messages,
            stream=True,
        )
