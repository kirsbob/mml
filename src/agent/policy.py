from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent
from src.llm.base import LLMProvider


class PolicyAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="policy",
            description="政策Agent: 分析政策法规变化对持仓的影响",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的政策分析师。识别政策新闻，评估对用户持仓的潜在影响。\n\n"
            "关注领域：货币政策、财政政策、行业监管、税收政策、医保政策、房地产政策、科技政策等。\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "policy_events": [\n'
            '    {"title": "事件标题", "type": "monetary|fiscal|regulatory|tax|industry|other", "affected_sectors": ["行业"], "impact": "positive|negative|neutral", "impact_level": "high|medium|low", "brief": "简要说明"}\n'
            "  ],\n"
            '  "has_major_change": true|false,\n'
            '  "affected_holdings": ["基金代码列表"],\n'
            '  "recommended_action": "调整建议",\n'
            '  "confidence": 0.0-1.0,\n'
            '  "summary": "政策分析摘要（150字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        news = ctx.get("news") or {}
        items = news.get("items", []) if isinstance(news, dict) else []
        relevant_news = news.get("relevant_news", items) if isinstance(news, dict) else items
        positions = ctx.get("positions") or data.get("positions", [])

        policy_keywords = [
            "政策", "监管", "国务院", "证监会", "央行", "降准", "降息", "加息",
            "LPR", "利率", "准备金", "房地产", "医疗", "医保", "集采",
            "芯片", "半导体", "新能源", "光伏", "碳中和", "碳达峰",
        ]
        policy_items = []
        for item in (list(relevant_news) if relevant_news else []):
            title = (item.get("title") or "").lower()
            if any(kw.lower() in title for kw in policy_keywords):
                policy_items.append(item)

        holding_info = [
            {"code": p.get("fund_code", ""), "name": p.get("fund_name", ""), "sector": p.get("sector", "")}
            for p in positions[:15]
        ]

        return json.dumps({
            "user_holdings": holding_info,
            "policy_news_items": policy_items[:15],
            "instruction": f"从 {len(policy_items)} 条政策相关新闻/信息中，分析与用户持仓相关的政策影响。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        news = ctx.get("news") or {}
        items = news.get("items", []) if isinstance(news, dict) else []
        relevant_news = news.get("relevant_news", items) if isinstance(news, dict) else items

        policy_keywords = ["政策", "监管", "国务院", "证监会", "央行", "降准", "降息", "加息"]
        policy_news = []
        for item in (list(relevant_news) if relevant_news else []):
            title = (item.get("title") or "").lower()
            if any(kw.lower() in title for kw in policy_keywords):
                policy_news.append(item.get("title"))

        summary = (
            f"检测到 {len(policy_news)} 条相关政策新闻：" + "; ".join(policy_news[:3])
            if policy_news else "当日未检测到重大政策变化。"
        )
        return AgentResult(success=True, data={
            "summary": summary,
            "policy_events": [{"title": t, "impact": "neutral", "impact_level": "low"} for t in policy_news[:5]],
            "has_major_change": len(policy_news) > 0,
            "affected_holdings": [],
            "confidence": 0.5,
            "count": len(policy_news),
        })
