from __future__ import annotations

from datetime import date
from typing import Any

from src.agent.base import AgentResult, BaseAgent


class ReportAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="report", description="报告Agent: 汇总所有Agent输出生成报告")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        task_type = data.get("task_type", "daily_analysis")

        sections: list[str] = []
        sections.append(f"# FundPilot AI 报告 ({date.today().isoformat()})\n")

        for agent_name in ("portfolio", "market", "news", "research", "risk", "strategy"):
            agent_data = ctx.get(agent_name)
            if agent_data and isinstance(agent_data, dict):
                summary = agent_data.get("summary", "")
                if summary:
                    sections.append(f"## {agent_name.upper()}\n{summary}\n")

        content = "\n---\n".join(sections)
        
        return AgentResult(success=True, data={
            "content": content,
            "section_count": len(sections),
            "agent_count": len(ctx),
        })
