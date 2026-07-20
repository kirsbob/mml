from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class NewsAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="news", description="新闻分析Agent: 摘要热点新闻、影响评估")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        news_data = ctx.get("news") or data.get("news_data", [])
        if not news_data:
            return AgentResult(success=True, data={
                "summary": "暂无新闻数据。",
                "count": 0,
            })

        titles = []
        for n in list(news_data)[:5]:
            titles.append(f"- {n.get('title', '')} ({n.get('source', '未知')})")

        return AgentResult(success=True, data={
            "summary": "重点新闻摘要：\n" + "\n".join(titles) if titles else "暂无新闻。",
            "count": len(titles),
            "items": [{"title": n.get("title"), "source": n.get("source")} for n in news_data[:5]],
        })
