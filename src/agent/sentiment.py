from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class SentimentAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="sentiment",
            description="情绪Agent: 综合多维度信息判断市场情绪",
            llm=llm,
            temperature=0.4,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的市场情绪分析师。综合市场数据、新闻、资金流向等信号，判断市场情绪。\n\n"
            "情绪分类：恐慌 / 偏悲观 / 中性 / 偏乐观 / 亢奋\n"
            "考量维度：指数涨跌、成交量、北向资金、新闻整体情绪、波动率、基金申赎情况等。\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "sentiment": "panic|bearish|neutral|bullish|euphoric",\n'
            '  "sentiment_label": "恐慌|偏悲观|中性|偏乐观|亢奋",\n'
            '  "signals": {"bullish": ["信号1"], "bearish": ["信号1"], "neutral": ["信号1"]},\n'
            '  "fear_greed_index_estimate": 0-100,\n'
            '  "contrarian_signal": true|false,\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "情绪分析摘要（100字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        market = ctx.get("market") or {}
        news_data = ctx.get("news") or {}
        optimization = ctx.get("optimization", {})
        portfolio = ctx.get("portfolio", {})

        return json.dumps({
            "market": {
                "regime": market.get("regime", "neutral"),
                "trend": market.get("trend", "unknown"),
                "summary": market.get("summary", ""),
            },
            "news_sentiment": news_data.get("overall_sentiment", "neutral") if isinstance(news_data, dict) else "neutral",
            "portfolio_return_pct": _safe_json(portfolio.get("return_pct", 0)),
            "optimization": {
                "regime": optimization.get("market_regime", "neutral"),
            },
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        portfolio = ctx.get("portfolio", {})
        return_pct = portfolio.get("return_pct", 0)
        optimization = ctx.get("optimization", {})
        regime = optimization.get("market_regime", "neutral")
        alerts = ctx.get("alerts", [])
        has_alerts = any(a.get("severity") in ("critical", "error") for a in alerts) if isinstance(alerts, list) else False

        sentiment_map = {"bull": "bullish", "bear": "bearish", "volatile": "bearish"}
        sentiment = sentiment_map.get(regime, "neutral")
        if has_alerts and sentiment != "bearish":
            sentiment = "bearish"

        return AgentResult(success=True, data={
            "sentiment": sentiment,
            "sentiment_label": {"bullish": "偏乐观", "bearish": "偏悲观", "neutral": "中性"}.get(sentiment, "中性"),
            "signals": {"bullish": [], "bearish": [], "neutral": []},
            "confidence": 0.6,
            "summary": f"市场情绪：{sentiment}（市场状态 {regime}，收益率 {return_pct:.2f}%）。",
        })
