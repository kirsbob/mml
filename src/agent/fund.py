from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class FundAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="fund", description="基金分析Agent: 分析基金业绩、风险、持仓")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        analysis_data = ctx.get("analysis", {}).get("fund", {})
        positions_raw = ctx.get("positions") or data.get("positions", [])

        evaluated = []
        for p in positions_raw[:10]:
            fid = p.get("fund_id")
            code = p.get("fund_code", "")
            name = p.get("fund_name", "")
            ret = p.get("return_pct", 0)
            val = p.get("current_value", 0)
            fund_metrics = analysis_data.get(code, {})
            evaluated.append({
                "fund_id": fid, "code": code, "name": name,
                "return_pct": ret, "value": val,
                "sharpe": fund_metrics.get("sharpe"),
                "max_drawdown": fund_metrics.get("max_drawdown"),
            })

        total_ret = sum(p.get("return_pct", 0) or 0 for p in positions_raw)
        avg_ret = total_ret / len(positions_raw) if positions_raw else 0

        winners = [p for p in evaluated if (p.get("return_pct") or 0) >= 0]
        losers = [p for p in evaluated if (p.get("return_pct") or 0) < 0]

        lines = []
        lines.append(f"持仓 {len(evaluated)} 只基金，平均收益率 {avg_ret:.2f}%。")
        if winners:
            lines.append(f"盈利基金 {len(winners)} 只：{', '.join(w.get('code','') for w in winners[:3])}。")
        if losers:
            lines.append(f"亏损基金 {len(losers)} 只：{', '.join(l.get('code','') for l in losers[:3])}。")

        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "evaluated": evaluated,
            "win_count": len(winners),
            "lose_count": len(losers),
        })
