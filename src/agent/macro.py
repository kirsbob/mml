from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class MacroAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="macro",
            description="宏观分析Agent: 分析宏观经济指标及其对持仓的影响",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的宏观经济分析师。根据宏观经济指标，分析对基金投资的影响。\n\n"
            "分析要点：\n"
            "1. 货币政策方向（宽松/紧缩/中性）及其对权益/债券市场的影响\n"
            "2. 通胀水平和趋势对资产配置的启示\n"
            "3. 经济增长预期对行业轮动的影响\n"
            "4. 利率走势对债券和股票估值的冲击\n"
            "5. 美债收益率和美元走势对 QDII 基金的影响\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "policy_stance": "loose|tight|neutral",\n'
            '  "inflation_trend": "rising|falling|stable|unknown",\n'
            '  "growth_outlook": "accelerating|decelerating|stable|unknown",\n'
            '  "rate_outlook": "rising|falling|stable|unknown",\n'
            '  "impact_on_equity": "positive|negative|neutral",\n'
            '  "impact_on_bond": "positive|negative|neutral",\n'
            '  "impact_on_qdii": "positive|negative|neutral",\n'
            '  "key_indicators": ["指标1: 数值", "指标2: 数值"],\n'
            '  "risk_level": "low|medium|high|critical",\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "宏观综合分析摘要（150字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        macro = ctx.get("macro_data") or data.get("macro_data", {})
        positions = ctx.get("positions") or data.get("positions", [])

        has_qdii = any("QDII" in str(p.get("fund_type", "")) for p in positions[:20])
        has_bond = any(
            t in str(p.get("fund_type", "")).lower()
            for t in ("bond", "money_market", "债券", "货币")
            for p in positions[:20]
        )

        return json.dumps({
            "cpi": _safe_json(macro.get("cpi")),
            "ppi": _safe_json(macro.get("ppi")),
            "pmi": _safe_json(macro.get("pmi")),
            "gdp": _safe_json(macro.get("gdp")),
            "interest_rate": _safe_json(macro.get("interest_rate")),
            "lpr_1y": _safe_json(macro.get("lpr_1y")),
            "lpr_5y": _safe_json(macro.get("lpr_5y")),
            "m2_growth": _safe_json(macro.get("m2_growth")),
            "us_bond_10y": _safe_json(macro.get("us_bond_10y")),
            "usd_index": _safe_json(macro.get("usd_index")),
            "gold_price": _safe_json(macro.get("gold_price")),
            "oil_price": _safe_json(macro.get("oil_price")),
            "portfolio_has_qdii": has_qdii,
            "portfolio_has_bond": has_bond,
            "instruction": "根据以上宏观数据，分析对投资者持仓的影响。数据为 None 表示未获取到该指标。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        macro = ctx.get("macro_data") or data.get("macro_data", {})

        cpi = macro.get("cpi")
        pmi = macro.get("pmi")
        lines = []
        if pmi is not None:
            lines.append(f"制造业PMI：{float(pmi):.1f}" if isinstance(pmi, (int, float)) else f"PMI：{pmi}")
        if cpi is not None:
            lines.append(f"CPI：{float(cpi):.2%}" if isinstance(cpi, (int, float)) else f"CPI：{cpi}")
        if not lines:
            lines.append("宏观数据暂未接入。")
        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "cpi": cpi, "pmi": pmi,
            "policy_stance": "neutral",
            "confidence": 0.5,
        })
