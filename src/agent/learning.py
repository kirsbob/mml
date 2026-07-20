from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class LearningAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="learning", description="学习Agent: 跟踪绩效、优化参数")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        suggestions = ctx.get("suggestions", [])
        optimization = ctx.get("optimization", {})
        portfolio = ctx.get("portfolio", {})

        return_pct = portfolio.get("return_pct", 0)
        regime = optimization.get("market_regime", "neutral")
        threshold = optimization.get("suggested_threshold", 0.05)
        data_points = optimization.get("data_points", 0)

        return AgentResult(success=True, data={
            "summary": f"收益率 {return_pct:.2f}%，市场状态 {regime}，建议调仓阈值 {threshold:.1%}（{data_points} 个数据点）。",
            "return_pct": return_pct,
            "threshold": threshold,
            "data_points": data_points,
            "suggestion_count": len(suggestions),
        })
