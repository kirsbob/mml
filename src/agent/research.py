from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class ResearchAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="research", description="投研Agent: 综合分析市场、基金、新闻输出研报")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        market = ctx.get("market", {})
        news = ctx.get("news", {})
        fund = ctx.get("fund", {})

        parts = []
        if market.get("summary"):
            parts.append(f"【市场】{market['summary']}")
        if news.get("summary"):
            parts.append(f"【新闻】{news['summary']}")
        if fund.get("summary"):
            parts.append(f"【基金】{fund['summary']}")

        if not parts:
            parts.append("数据不足，无法生成综合投研。")

        return AgentResult(success=True, data={
            "summary": "\n".join(parts),
            "market_confidence": market.get("regime", "neutral"),
        })
