from __future__ import annotations

from typing import Any

import pytest

from src.agent.base import AgentResult, BaseAgent


class SimpleAgent(BaseAgent):
    async def process(self, data: dict[str, Any]) -> AgentResult:
        return AgentResult(success=True, data={"echo": data})


@pytest.mark.asyncio
async def test_agent_process() -> None:
    agent = SimpleAgent(name="test-agent", description="test")
    result = await agent.process({"key": "value"})
    assert result.success is True
    assert result.data == {"echo": {"key": "value"}}


@pytest.mark.asyncio
async def test_agent_to_ai_output() -> None:
    agent = SimpleAgent(name="test-agent", description="test")
    result = await agent.process({"msg": "hello"})
    output = result.to_ai_output()
    assert output.confidence == 1.0
    assert output.content == {"echo": {"msg": "hello"}}


@pytest.mark.asyncio
async def test_agent_name() -> None:
    agent = SimpleAgent(name="my-agent", description="test")
    assert agent.name == "my-agent"
    assert "my-agent" in repr(agent)
