from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from src.agent.base import AgentResult, BaseAgent
from src.llm.base import LLMProvider

logger = logging.getLogger(__name__)


class LLMAgent(BaseAgent):
    """Base agent with LLM integration, retry, and rule-based fallback.

    Subclasses must override:
      - system_prompt (str): The system prompt for the LLM.
      - build_user_prompt(data: dict) -> str: Build the user message from input data.
      - fallback_process(data: dict) -> AgentResult: Rule-based fallback logic.
    """

    def __init__(
        self,
        name: str,
        description: str,
        llm: LLMProvider | None = None,
        temperature: float = 0.4,
        model: str | None = None,
        max_retries: int = 3,
    ) -> None:
        super().__init__(name, description)
        self._llm = llm
        self._temperature = temperature
        self._model = model
        self._max_retries = max_retries

    @property
    def system_prompt(self) -> str:
        raise NotImplementedError("Subclasses must define system_prompt")

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        raise NotImplementedError("Subclasses must implement build_user_prompt")

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        raise NotImplementedError("Subclasses must implement fallback_process")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        if self._llm is None:
            logger.info("LLM not configured for %s; using fallback", self.name)
            return await self.fallback_process(data)

        try:
            user_prompt = await self.build_user_prompt(data)
        except Exception as e:
            logger.error("Failed to build prompt for %s: %s", self.name, e)
            return await self.fallback_process(data)

        chat_kwargs: dict[str, Any] = {"temperature": self._temperature}
        if self._model is not None:
            chat_kwargs["model"] = self._model

        raw = None
        last_error = ""

        for attempt in range(1, self._max_retries + 1):
            try:
                raw = await self._llm.chat(
                    [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    **chat_kwargs,
                )
                break
            except Exception as e:
                last_error = str(e)[:200]
                if attempt < self._max_retries:
                    delay = 2.0 ** attempt
                    logger.warning(
                        "LLM call failed for %s (attempt %d/%d): %s, retrying in %.1fs",
                        self.name, attempt, self._max_retries, last_error, delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "LLM call failed for %s after %d attempts: %s",
                        self.name, self._max_retries, last_error,
                    )

        if raw is None:
            return await self.fallback_process(data)

        if not raw.strip():
            logger.warning("Empty LLM response for %s; using fallback", self.name)
            return await self.fallback_process(data)

        parsed = self.parse_llm_output(raw)
        if parsed is None:
            logger.warning("Failed to parse LLM output for %s; using fallback", self.name)
            return await self.fallback_process(data)

        validated = self.validate_output(parsed)
        if not validated:
            logger.warning("LLM output validation failed for %s; using fallback", self.name)
            return await self.fallback_process(data)

        confidence = float(parsed.get("confidence", 0.5))
        return AgentResult(
            success=True,
            data=parsed,
            confidence=min(max(confidence, 0.0), 1.0),
        )

    async def _call_llm_direct(
        self, system: str, user: str, temperature: float | None = None
    ) -> str | None:
        if self._llm is None:
            return None
        try:
            chat_kwargs2: dict[str, Any] = {"temperature": temperature or self._temperature}
            if self._model is not None:
                chat_kwargs2["model"] = self._model
            return await self._llm.chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                **chat_kwargs2,
            )
        except Exception as e:
            logger.error("Direct LLM call failed for %s: %s", self.name, e)
            return None

    def parse_llm_output(self, raw: str) -> dict[str, Any] | None:
        """Extract JSON from LLM response. Handles markdown code fences and raw JSON."""
        cleaned = raw.strip()

        # Try ```json ... ``` fences
        m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()

        # Try raw JSON object extraction
        if not cleaned.startswith("{"):
            m = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if m:
                cleaned = m.group(0)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            if isinstance(raw, str) and len(raw) > 10:
                return {
                    "summary": raw[:600],
                    "confidence": 0.3,
                    "_parse_error": "JSON extraction failed, raw text returned",
                }
            return None

    def validate_output(self, parsed: dict[str, Any]) -> bool:
        """Check that parsed output has at least a summary or confidence field."""
        return "summary" in parsed or "confidence" in parsed or "analysis" in parsed


def _safe_json(obj: Any) -> Any:
    """Convert non-serializable objects (Decimal, datetime) to JSON-safe types."""
    if obj is None:
        return None
    try:
        return float(obj)
    except (TypeError, ValueError):
        return str(obj)
