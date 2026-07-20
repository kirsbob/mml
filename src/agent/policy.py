from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class PolicyAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="policy", description="政策Agent: 分析政策面影响")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        news = ctx.get("news", {})
        items = news.get("items", []) if isinstance(news, dict) else []

        policy_keywords = ["政策", "监管", "国务院", "证监会", "央行", "降准", "降息", "加息"]
        policy_news = []
        for item in items:
            title = (item.get("title") or "").lower()
            if any(kw.lower() in title for kw in policy_keywords):
                policy_news.append(item.get("title"))

        if policy_news:
            summary = f"检测到 {len(policy_news)} 条相关政策新闻：" + "; ".join(policy_news[:3])
        else:
            summary = "当日未检测到重大政策变化。"

        return AgentResult(success=True, data={
            "summary": summary,
            "policy_items": policy_news,
            "count": len(policy_news),
        })
