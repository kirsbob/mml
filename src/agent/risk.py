from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class RiskAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="risk",
            description="风控Agent: 评估持仓风险、识别黑天鹅事件",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的风险控制专家。识别持仓中的各类风险，评估严重程度，给出应对建议。\n\n"
            "风险类型：\n"
            "- 集中度风险：单只基金/单一行业占比过高\n"
            "- 市场风险：系统性下跌、波动率飙升\n"
            "- 信用风险：债券违约、基金经理变更\n"
            "- 流动性风险：规模过小、清盘风险\n"
            "- 黑天鹅：战争、金融危机、重大政策突变、行业利空\n"
            "- 连续下跌：触发暂停加仓信号\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "risk_level": "low|medium|high|critical",\n'
            '  "alerts": [{"type": "类型", "severity": "warning|error|critical", "title": "标题", "description": "描述", "affected_funds": ["代码"]}],\n'
            '  "concentration_warnings": [{"fund_code": "代码", "current_pct": 0.0, "threshold": 0.4, "message": "说明"}],\n'
            '  "black_swan_events": [{"event": "事件", "probability": "low|medium|high", "impact": "说明"}],\n'
            '  "recommended_actions": ["建议1", "建议2"],\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "风险分析摘要（150字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        alerts = ctx.get("alerts") or data.get("alert_data", [])
        positions = ctx.get("positions") or data.get("positions", [])
        market = ctx.get("market") or {}
        portfolio = ctx.get("portfolio") or {}
        fund_data = ctx.get("fund") or {}

        pos_info = []
        for p in positions[:15]:
            pos_info.append({
                "fund_code": p.get("fund_code", ""),
                "fund_name": p.get("fund_name", ""),
                "current_pct": _safe_json(p.get("current_pct", 0)),
                "return_pct": _safe_json(p.get("return_pct")),
                "sector": p.get("sector", ""),
            })

        return json.dumps({
            "positions": pos_info,
            "existing_alerts": alerts[:10] if isinstance(alerts, list) else [],
            "market_trend": market.get("trend", "unknown"),
            "market_regime": market.get("regime", "neutral"),
            "portfolio_total_value": _safe_json(portfolio.get("total_value", 0)),
            "fund_analysis": fund_data.get("summary", "") if isinstance(fund_data, dict) else "",
            "instruction": "分析持仓风险，特别注意集中度、市场下行风险和黑天鹅事件。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        alerts = ctx.get("alerts") or data.get("alert_data", [])
        alert_count = len(alerts)
        critical = [a for a in alerts if a.get("severity") == "critical"]
        errors = [a for a in alerts if a.get("severity") == "error"]

        lines = [f"风控告警：{alert_count} 条"]
        if critical:
            lines.append(f"严重告警 {len(critical)} 条")
        if errors:
            lines.append(f"错误告警 {len(errors)} 条")
        if not alerts:
            lines.append("当前无未解决告警。")

        risk_level = "critical" if critical else ("high" if errors else "low")
        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "risk_level": risk_level,
            "alerts": alerts[:10] if isinstance(alerts, list) else [],
            "alert_count": alert_count,
            "critical_count": len(critical),
            "has_alerts": alert_count > 0,
            "concentration_warnings": [],
            "black_swan_events": [],
            "confidence": 0.7,
        })
