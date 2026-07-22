from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class PortfolioAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="portfolio",
            description="组合Agent: 分析组合配置、集中度、再平衡需求",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的投资组合管理专家。分析组合的资产配置合理性、集中度风险、再平衡需求。\n\n"
            "分析维度：\n"
            "1. 资产配置：股票/债券/现金/黄金/QDII 比例是否合理\n"
            "2. 行业集中度：是否存在单一行业（医药/科技/消费/金融等）占比过高\n"
            "3. 单只基金集中度：是否有单只基金占比超过安全阈值\n"
            "4. 再平衡建议：偏离目标配置的基金是否需要调整\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "allocation_summary": "配置总结",\n'
            '  "sector_breakdown": {"医药": 0.0, "科技": 0.0, "消费": 0.0, "金融": 0.0, "其他": 0.0},\n'
            '  "concentration_alerts": [{"type": "fund|sector", "name": "名称", "current_pct": 0.0, "threshold": 0.0, "severity": "warning|error|critical"}],\n'
            '  "diversification_score": 0-100,\n'
            '  "rebalance_needed": true|false,\n'
            '  "rebalance_priority": [{"fund_code": "代码", "action": "buy|sell|hold", "deviation": 0.0}],\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "组合分析摘要（200字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        position = ctx.get("position", {})
        positions_raw = ctx.get("positions") or data.get("positions", [])
        portfolio = ctx.get("portfolio", {})

        pos_detail = []
        for p in positions_raw[:15]:
            pos_detail.append({
                "fund_code": p.get("fund_code", ""),
                "fund_name": p.get("fund_name", ""),
                "current_pct": _safe_json(p.get("current_pct", 0)),
                "target_pct": _safe_json(p.get("target_pct", 0)),
                "return_pct": _safe_json(p.get("return_pct")),
                "sector": p.get("sector", ""),
                "fund_type": p.get("fund_type", ""),
                "current_value": _safe_json(p.get("current_value", 0)),
            })

        return json.dumps({
            "portfolio_name": portfolio.get("name", ""),
            "total_value": _safe_json(portfolio.get("total_value", 0)),
            "total_return": _safe_json(portfolio.get("total_return", 0)),
            "return_pct": _safe_json(portfolio.get("return_pct", 0)),
            "positions": pos_detail,
            "concentration_analysis": position.get("analysis", "") if isinstance(position, dict) else "",
            "position_count": len(positions_raw),
            "instruction": f"分析以上 {len(pos_detail)} 只基金的组合配置合理性，识别集中度风险。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        position = ctx.get("position", {})
        positions_raw = ctx.get("positions") or data.get("positions", [])
        portfolio = ctx.get("portfolio", {})

        total_value = portfolio.get("total_value", 0)
        total_return = portfolio.get("total_return", 0)
        return_pct = portfolio.get("return_pct", 0)
        concentration = position.get("concentration", "未知") if isinstance(position, dict) else "未知"

        lines = [
            f"总资产 ¥{total_value:,.2f}" if total_value else "",
            f"累计收益 ¥{total_return:,.2f}（{return_pct:.2f}%）" if return_pct else "",
            f"持仓 {len(positions_raw)} 只基金，{concentration}。",
        ]
        return AgentResult(success=True, data={
            "summary": "\n".join(l for l in lines if l),
            "total_value": total_value,
            "total_return": total_return,
            "return_pct": return_pct,
            "position_count": len(positions_raw),
            "concentration_alerts": [],
            "rebalance_needed": False,
            "diversification_score": 60,
            "confidence": 0.6,
        })
