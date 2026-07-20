from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class StrategyAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="strategy", description="策略Agent: 根据分析结果调整投资策略参数")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        optimization = ctx.get("optimization", {})
        suggestions = ctx.get("suggestions", [])

        regime = optimization.get("market_regime", "neutral")
        suggested_threshold = optimization.get("suggested_threshold", 0.05)
        confidence = optimization.get("confidence", 0.5)

        strategy_desc = {
            "bull": "进攻型策略：适当提高高风险资产比例",
            "bear": "防御型策略：降低权益仓位，增加债券/现金比例",
            "volatile": "波动策略：收紧风控参数，降低开仓频率",
            "neutral": "均衡策略：按目标配置持有",
        }

        sug_high = [s for s in suggestions if s.get("priority") == "high"]
        sug_text = "; ".join(s.get("action", "") for s in sug_high[:3]) if sug_high else "暂无高优先建议"

        return AgentResult(success=True, data={
            "summary": f"市场状态 {regime}，建议 {strategy_desc.get(regime, '均衡策略')}。调仓阈值 {suggested_threshold:.1%}（置信度 {confidence:.0%}）。高优先建议：{sug_text}",
            "regime": regime,
            "suggested_threshold": suggested_threshold,
            "confidence": confidence,
            "high_priority_count": len(sug_high),
        })
