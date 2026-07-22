from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent
from src.llm.base import LLMProvider


class ResearchAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="research",
            description="投研Agent: 综合分析市场/基金/新闻输出研报，回答用户问题",
            llm=llm,
            temperature=0.4,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的投资研究专家。结合市场数据、基金分析、宏观环境、新闻事件，输出综合研究报告。\n\n"
            "注意：你是投资决策辅助工具，不承诺收益。所有分析须提及依据和不确定性。\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "market_review": "市场回顾（100字）",\n'
            '  "fund_review": "基金点评（100字）",\n'
            '  "macro_overview": "宏观环境概述（100字）",\n'
            '  "key_findings": ["发现1", "发现2", "发现3"],\n'
            '  "risks_to_watch": ["风险点1", "风险点2"],\n'
            '  "confidence": 0.0-1.0,\n'
            '  "disclaimer": "本报告仅供决策参考，不构成投资建议，不保证收益。",\n'
            '  "summary": "综合研报摘要（300字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        market = ctx.get("market") or {}
        news = ctx.get("news") or {}
        fund = ctx.get("fund") or {}
        macro = ctx.get("macro") or {}
        risk = ctx.get("risk") or {}
        sentiment = ctx.get("sentiment") or {}

        return json.dumps({
            "market": self._safe_get(market, "summary", ""),
            "market_trend": self._safe_get(market, "trend", "unknown"),
            "news_sentiment": self._safe_get(news, "overall_sentiment", "neutral"),
            "news_summary": self._safe_get(news, "summary", ""),
            "fund_summary": self._safe_get(fund, "summary", "") if isinstance(fund, dict) else "",
            "macro_summary": self._safe_get(macro, "summary", ""),
            "risk_level": self._safe_get(risk, "risk_level", "low") if isinstance(risk, dict) else "low",
            "sentiment": self._safe_get(sentiment, "sentiment", "neutral") if isinstance(sentiment, dict) else "neutral",
            "instruction": "综合以上所有维度的分析结果，生成研究报告。",
        }, ensure_ascii=False, default=str)

    @staticmethod
    def _safe_get(d: dict, key: str, default: Any = "") -> Any:
        if isinstance(d, dict):
            return d.get(key, default)
        return default

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        market = ctx.get("market") or {}
        news = ctx.get("news") or {}
        fund = ctx.get("fund") or {}

        parts = []
        if market.get("summary"):
            parts.append(f"【市场】{market['summary']}")
        if isinstance(news, dict) and news.get("summary"):
            parts.append(f"【新闻】{news['summary']}")
        if isinstance(fund, dict) and fund.get("summary"):
            parts.append(f"【基金】{fund['summary']}")
        if not parts:
            parts.append("数据不足，无法生成综合投研。")

        return AgentResult(success=True, data={
            "summary": "\n".join(parts),
            "market_confidence": market.get("regime", "neutral"),
            "confidence": 0.5,
            "disclaimer": "本报告仅供决策参考，不构成投资建议，不保证收益。",
        })
