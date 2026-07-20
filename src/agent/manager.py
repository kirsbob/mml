from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent
from src.message_bus.event import Event, EventType
from src.message_bus.message_bus import MessageBus, get_message_bus


class ManagerAgent(BaseAgent):
    def __init__(self, bus: MessageBus | None = None) -> None:
        super().__init__(
            name="manager",
            description="管理Agent: 负责任务调度，不执行分析",
        )
        self._bus = bus or get_message_bus()
        self._agents: dict[str, BaseAgent] = {}

    def register_agent(self, agent: BaseAgent) -> None:
        self._agents[agent.name] = agent

    async def process(self, data: dict[str, Any]) -> AgentResult:
        task_type = data.get("task_type", "")

        if task_type == "daily_analysis":
            return await self._run_daily_pipeline(data)
        elif task_type == "generate_report":
            return await self._generate_report(data)
        elif task_type == "rebalance":
            return await self._run_rebalance(data)
        else:
            return AgentResult(success=False, error=f"Unknown task: {task_type}")

    async def _run_daily_pipeline(self, data: dict[str, Any]) -> AgentResult:
        pipeline = ["market", "news", "macro", "fund", "research", "risk", "strategy", "portfolio", "report"]
        context = data.get("context", {})

        for agent_name in pipeline:
            agent = self._agents.get(agent_name)
            if agent is None:
                continue
            result = await agent.process({"context": context, **data})
            context[agent_name] = result.data if result.success else None

            if agent_name == "market":
                await self._bus.publish(Event(EventType.MARKET_UPDATED, result.data, self.name))
            elif agent_name == "news":
                await self._bus.publish(Event(EventType.NEWS_UPDATED, result.data, self.name))
            elif agent_name == "macro":
                await self._bus.publish(Event(EventType.MACRO_UPDATED, result.data, self.name))
            elif agent_name == "fund":
                await self._bus.publish(Event(EventType.FUND_ANALYZED, result.data, self.name))
            elif agent_name == "portfolio":
                await self._bus.publish(Event(EventType.PORTFOLIO_UPDATED, result.data, self.name))
            elif agent_name == "risk" and not result.success:
                await self._bus.publish(Event(EventType.RISK_WARNING, result.data, self.name))
                break

        return AgentResult(success=True, data=context)

    async def _generate_report(self, data: dict[str, Any]) -> AgentResult:
        report_agent = self._agents.get("report")
        if report_agent is None:
            return AgentResult(success=False, error="ReportAgent not registered")
        result = await report_agent.process(data)
        if result.success:
            await self._bus.publish(Event(EventType.DAILY_REPORT_READY, result.data, self.name))
        return result

    async def _run_rebalance(self, data: dict[str, Any]) -> AgentResult:
        results = {}
        for name in ["risk", "strategy", "portfolio"]:
            agent = self._agents.get(name)
            if agent:
                result = await agent.process(data)
                results[name] = result
        return AgentResult(success=True, data=results)
