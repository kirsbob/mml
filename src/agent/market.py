from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class MarketAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="market",
            description="市场分析Agent: 分析大盘指数、行业表现、市场趋势",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的市场分析专家。根据提供的市场数据，分析当前市场状态并输出结构化 JSON。\n\n"
            "分析要点：\n"
            "1. 判断市场整体趋势（牛市/熊市/震荡/波动加剧）\n"
            "2. 识别领涨/领跌板块\n"
            "3. 评估市场风险水平\n"
            "4. 给出短期（1周）和中期（1月）展望\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "trend": "bullish|bearish|range_bound|volatile",\n'
            '  "regime": "bull|bear|volatile|neutral",\n'
            '  "momentum": "positive|negative|neutral",\n'
            '  "leading_sectors": ["行业1", "行业2"],\n'
            '  "lagging_sectors": ["行业3"],\n'
            '  "risk_signals": ["信号1", "信号2"],\n'
            '  "short_term_outlook": "1周展望",\n'
            '  "medium_term_outlook": "1月展望",\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "综合分析摘要（100字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        analysis_data = ctx.get("analysis", {}).get("market", {})
        suggestion_data = ctx.get("suggestions", [])
        optimization = ctx.get("optimization", {})
        indices = ctx.get("indices") or data.get("indices", [])

        return json.dumps(
            {
                "market_analysis": analysis_data,
                "optimization": {
                    "regime": optimization.get("market_regime", "neutral"),
                    "suggested_threshold": _safe_json(optimization.get("suggested_threshold")),
                    "confidence": _safe_json(optimization.get("confidence")),
                },
                "indices": indices[:10] if indices else [],
                "suggestions": suggestion_data[:5] if suggestion_data else [],
            },
            ensure_ascii=False,
            default=str,
        )

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        analysis_data = ctx.get("analysis", {}).get("market", {})
        optimization = ctx.get("optimization", {})

        regime = optimization.get("market_regime", "neutral")
        momentum = analysis_data.get("momentum_1m")
        trend = analysis_data.get("trend", "unknown")

        lines = [f"市场状态：{regime}"]
        if trend and trend != "unknown":
            lines.append(f"趋势判断：{trend}")
        if momentum:
            val = f"{float(momentum):.2%}" if isinstance(momentum, (int, float)) else str(momentum)
            lines.append(f"月动量：{val}")
        lines.append(
            "市场整体运行平稳。" if regime in ("neutral", "bull")
            else "市场波动加大，注意风险控制。"
        )
        return AgentResult(success=True, data={
            "trend": trend,
            "regime": regime,
            "momentum": "positive" if isinstance(momentum, (int, float)) and momentum > 0 else "neutral",
            "summary": " ".join(lines),
            "leading_sectors": [],
            "lagging_sectors": [],
            "risk_signals": [],
            "confidence": 0.6,
        })
