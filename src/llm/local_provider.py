from __future__ import annotations

from typing import Any

from src.llm.base import LLMProvider


class LocalProvider(LLMProvider):
    def __init__(self, endpoint: str = "http://localhost:1234/v1") -> None:
        self.endpoint = endpoint

    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.endpoint}/chat/completions",
                json={
                    "messages": messages,
                    "temperature": kwargs.get("temperature", 0.7),
                },
            )
            data = response.json()
            return data["choices"][0]["message"]["content"]

    async def embedding(self, text: str, **kwargs: Any) -> list[float]:
        import httpx

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.endpoint}/embeddings",
                json={"input": text},
            )
            data = response.json()
            return data["data"][0]["embedding"]

    async def reasoning(self, prompt: str, **kwargs: Any) -> str:
        messages = [{"role": "user", "content": prompt}]
        return await self.chat(messages, **kwargs)

    async def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Any:
        import httpx

        async with httpx.AsyncClient() as client:
            return await client.post(
                f"{self.endpoint}/chat/completions",
                json={"messages": messages, "stream": True},
            )
