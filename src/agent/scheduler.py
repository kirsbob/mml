from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class SchedulerAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="scheduler", description="调度Agent: 管理定时任务状态")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        now = __import__("datetime").datetime.now()

        pipeline_time = data.get("pipeline_time", "auto")
        task_type = data.get("task_type", "daily_analysis")

        return AgentResult(success=True, data={
            "summary": f"调度时间 {now.strftime('%Y-%m-%d %H:%M')}，任务类型 {task_type}，触发方式 {pipeline_time}。",
            "triggered_at": now.isoformat(),
            "task_type": task_type,
        })
