from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class MarketAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="market", description="市场分析Agent: 分析大盘指数、行业表现、市场趋势")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        analysis_data = ctx.get("analysis", {}).get("market", {})
        suggestion_data = ctx.get("suggestions", [])
        optimization = ctx.get("optimization", {})

        regime = optimization.get("market_regime", "neutral")
        momentum = analysis_data.get("momentum_1m")
        trend = analysis_data.get("trend", "unknown")

        lines = [f"市场状态：{regime}"]
        if trend and trend != "unknown":
            lines.append(f"趋势判断：{trend}")
        if momentum:
            lines.append(f"月动量：{float(momentum):.2%}" if isinstance(momentum, (int, float)) else f"月动量：{momentum}")
        lines.append("市场整体运行平稳。" if regime in ("neutral", "bull") else "市场波动加大，注意风险控制。")

        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "regime": regime,
            "trend": trend,
            "detail": analysis_data,
        })
