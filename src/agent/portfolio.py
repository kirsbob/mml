from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class PortfolioAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="portfolio", description="组合Agent: 分析组合配置、集中度、再平衡需求")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        position = ctx.get("position", {})
        positions_raw = ctx.get("positions") or data.get("positions", [])
        portfolio = ctx.get("portfolio", {})

        total_value = portfolio.get("total_value", 0)
        total_return = portfolio.get("total_return", 0)
        return_pct = portfolio.get("return_pct", 0)

        concentration = position.get("concentration", "未知")
        position_count = position.get("position_count", len(positions_raw))
        analysis_text = position.get("analysis", "")

        lines = [
            f"总资产 ¥{total_value:,.2f}" if total_value else "",
            f"累计收益 ¥{total_return:,.2f}（{return_pct:.2f}%）" if return_pct is not None else "",
            f"持仓 {position_count} 只基金，{concentration}。",
            analysis_text,
        ]

        return AgentResult(success=True, data={
            "summary": "\n".join(l for l in lines if l),
            "total_value": total_value,
            "total_return": total_return,
            "return_pct": return_pct,
            "position_count": position_count,
        })
