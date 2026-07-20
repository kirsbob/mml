from __future__ import annotations

from enum import Enum
from typing import Any, Callable

from src.state_machine.task import Task


class WorkflowStep(str, Enum):
    SCHEDULER = "scheduler"
    MARKET = "market"
    NEWS = "news"
    MACRO = "macro"
    FUND = "fund"
    RESEARCH = "research"
    RISK = "risk"
    STRATEGY = "strategy"
    PORTFOLIO = "portfolio"
    REPORT = "report"


StepHandler = Callable[[dict[str, Any]], Any]


class WorkflowPipeline:
    def __init__(self) -> None:
        self._steps: list[dict[str, Any]] = []

    def add_step(self, name: WorkflowStep, handler: StepHandler) -> None:
        self._steps.append({"name": name, "handler": handler})

    async def execute(self, context: dict[str, Any]) -> dict[str, Any]:
        results = {}
        for step in self._steps:
            task = Task(task_id=f"{step['name'].value}_{id(step)}", task_type=step["name"].value)
            task.start()
            try:
                result = await step["handler"](context)
                task.complete(result)
                results[step["name"].value] = {"status": "completed", "result": result}
            except Exception as e:
                task.fail(str(e))
                results[step["name"].value] = {"status": "failed", "error": str(e)}
                break
            context.update(result)
        return results

    def clear(self) -> None:
        self._steps.clear()
