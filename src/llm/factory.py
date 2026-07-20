from __future__ import annotations

from src.core.config import settings
from src.llm.base import LLMProvider

_providers: dict[str, LLMProvider] = {}


def get_llm_provider(name: str | None = None) -> LLMProvider:
    provider_name = name or settings.ai_provider

    if provider_name in _providers:
        return _providers[provider_name]

    if provider_name == "openai":
        from src.llm.openai_provider import OpenAIProvider
        provider: LLMProvider = OpenAIProvider()
    elif provider_name == "deepseek":
        from src.llm.deepseek_provider import DeepSeekProvider
        provider = DeepSeekProvider()
    elif provider_name == "qwen":
        from src.llm.qwen_provider import QwenProvider
        provider = QwenProvider()
    elif provider_name == "local":
        from src.llm.local_provider import LocalProvider
        provider = LocalProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {provider_name}")

    _providers[provider_name] = provider
    return provider
