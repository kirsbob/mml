from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class StrategyAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="strategy",
            description="策略Agent: 汇总所有Agent输出生成调仓策略",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的首席策略官。汇总市场、宏观、基金、风险、情绪等分析结果，生成具体的调仓策略建议。\n\n"
            "输出要求：\n"
            "1. 策略总纲：基于市场状态确定大类资产配置方向\n"
            "2. 调仓建议：具体的加减仓操作，附带金额/比例和理由\n"
            "3. 风险提示：调仓后的风险敞口变化\n\n"
            "重要声明：本建议仅供决策参考，不构成投资建议，不保证收益。用户需自行判断是否执行。\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "strategy": "策略总纲描述",\n'
            '  "market_regime": "bull|bear|volatile|neutral",\n'
            '  "rebalance_suggestions": [\n'
            '    {"fund_code": "代码", "fund_name": "名称", "direction": "buy|sell|reduce|hold", "current_pct": 0.0, "target_pct": 0.0, "reason": "理由", "priority": "high|medium|low"}\n'
            "  ],\n"
            '  "asset_allocation": {"equity": 0.0, "bond": 0.0, "cash": 0.0, "gold": 0.0, "qdii": 0.0},\n'
            '  "risk_assessment": "调仓后风险评估",\n'
            '  "confidence": 0.0-1.0,\n'
            '  "disclaimer": "本建议仅供决策参考，不构成投资建议，不保证收益。是否执行调仓由用户自行决定。",\n'
            '  "summary": "策略摘要（200字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        market = ctx.get("market") or {}
        macro = ctx.get("macro") or {}
        fund = ctx.get("fund") or {}
        risk = ctx.get("risk") or {}
        sentiment = ctx.get("sentiment") or {}
        portfolio = ctx.get("portfolio") or {}
        optimization = ctx.get("optimization", {})
        suggestions = ctx.get("suggestions", [])

        return json.dumps({
            "market_analysis": market.get("summary", ""),
            "market_regime": market.get("regime", optimization.get("market_regime", "neutral")),
            "macro_analysis": macro.get("summary", ""),
            "macro_policy_stance": macro.get("policy_stance", "unknown"),
            "fund_analysis": fund.get("summary", "") if isinstance(fund, dict) else "",
            "fund_evaluations": [
                {"code": e.get("fund_code"), "verdict": e.get("verdict"), "score": e.get("score")}
                for e in (fund.get("evaluated", []) if isinstance(fund, dict) else [])[:10]
            ],
            "risk_level": risk.get("risk_level", "low") if isinstance(risk, dict) else "low",
            "risk_alerts": risk.get("alerts", [])[:5] if isinstance(risk, dict) else [],
            "sentiment": sentiment.get("sentiment", "neutral") if isinstance(sentiment, dict) else "neutral",
            "portfolio": {
                "total_value": _safe_json(portfolio.get("total_value", 0)),
                "return_pct": _safe_json(portfolio.get("return_pct", 0)),
                "position_count": portfolio.get("position_count", 0),
            },
            "existing_suggestions": suggestions[:10] if suggestions else [],
            "instruction": "基于以上所有分析结果，生成完整的调仓策略建议。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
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

        sug_high = [s for s in suggestions if s.get("priority") == "high"][:3] if suggestions else []
        return AgentResult(success=True, data={
            "strategy": strategy_desc.get(regime, "均衡策略"),
            "market_regime": regime,
            "rebalance_suggestions": [
                {
                    "fund_code": s.get("fund_code", ""),
                    "direction": s.get("action", "hold"),
                    "reason": s.get("title", ""),
                    "priority": s.get("priority", "medium"),
                }
                for s in sug_high
            ],
            "suggested_threshold": suggested_threshold,
            "confidence": confidence,
            "summary": f"市场状态 {regime}，{strategy_desc.get(regime, '均衡策略')}。调仓阈值 {suggested_threshold:.1%}。",
            "disclaimer": "本建议仅供决策参考，不构成投资建议，不保证收益。是否执行调仓由用户自行决定。",
        })
