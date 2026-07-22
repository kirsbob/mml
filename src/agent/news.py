from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent
from src.llm.base import LLMProvider


class NewsAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="news",
            description="新闻分析Agent: 摘要热点新闻、按持仓相关度过滤",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的新闻分析专家。分析财经新闻，筛选出与用户持仓相关的关键信息。\n\n"
            "任务：\n"
            "1. 识别与用户持仓基金/行业直接相关的新闻\n"
            "2. 判断每条相关新闻的情绪（正面/负面/中性）\n"
            "3. 评估新闻对持仓的潜在影响\n"
            "4. 过滤掉无关噪声新闻\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "relevant_news": [\n'
            '    {"title": "新闻标题", "sentiment": "positive|negative|neutral", "impact_level": "high|medium|low", "affected_funds": ["基金代码"], "affected_sectors": ["行业"], "summary_30words": "30字摘要"}\n'
            "  ],\n"
            '  "irrelevant_count": 0,\n'
            '  "overall_sentiment": "positive|negative|neutral|mixed",\n'
            '  "key_events": ["关键事件1", "关键事件2"],\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "新闻综合分析摘要（150字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        news_data = ctx.get("news_data") or data.get("news_data", [])
        holdings = ctx.get("holdings") or data.get("holdings", [])
        positions = ctx.get("positions") or data.get("positions", [])

        holding_info = []
        for h in (holdings or positions)[:20]:
            holding_info.append({
                "code": h.get("fund_code", ""),
                "name": h.get("fund_name", ""),
                "sector": h.get("sector", ""),
            })

        news_items = []
        for n in (list(news_data) if news_data else [])[:30]:
            news_items.append({
                "title": n.get("title", ""),
                "source": n.get("source", ""),
                "summary": n.get("summary", "")[:200] if n.get("summary") else "",
                "category": n.get("category", ""),
                "published_at": str(n.get("published_at", "")),
            })

        return json.dumps({
            "user_holdings": holding_info,
            "news_items": news_items,
            "instruction": f"请从 {len(news_items)} 条新闻中筛选出与用户持仓相关的新闻，忽略无关内容。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        news_data = ctx.get("news_data") or data.get("news_data", [])
        if not news_data:
            return AgentResult(success=True, data={
                "summary": "暂无新闻数据。",
                "relevant_news": [],
                "irrelevant_count": 0,
                "overall_sentiment": "neutral",
                "confidence": 0.5,
            })

        items = list(news_data)[:5]
        relevant = [
            {
                "title": n.get("title", ""),
                "sentiment": "neutral",
                "impact_level": "low",
                "summary_30words": (n.get("summary") or "")[:30],
            }
            for n in items
        ]
        titles = [f"- {n.get('title', '')} ({n.get('source', '未知')})" for n in items]
        return AgentResult(success=True, data={
            "summary": "新闻摘要（规则模式）：\n" + "\n".join(titles) if titles else "暂无新闻。",
            "relevant_news": relevant,
            "irrelevant_count": 0,
            "overall_sentiment": "neutral",
            "confidence": 0.5,
            "count": len(titles),
        })
