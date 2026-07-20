from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class SentimentAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="sentiment", description="情绪Agent: 分析市场情绪")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        portfolio = ctx.get("portfolio", {})
        return_pct = portfolio.get("return_pct", 0)
        optimization = ctx.get("optimization", {})
        regime = optimization.get("market_regime", "neutral")
        alerts = ctx.get("alerts", [])
        has_alerts = any(a.get("severity") in ("critical", "error") for a in alerts) if isinstance(alerts, list) else False

        if regime == "bull":
            sentiment = "乐观"
        elif regime == "bear":
            sentiment = "悲观"
        elif has_alerts:
            sentiment = "谨慎"
        else:
            sentiment = "中性"

        return AgentResult(success=True, data={
            "summary": f"市场情绪：{sentiment}（市场状态 {regime}，收益率 {return_pct:.2f}%）。",
            "sentiment": sentiment,
            "regime": regime,
        })
