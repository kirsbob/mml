from __future__ import annotations

from typing import Any

from src.domain.task_state import TaskState, TaskStatus


class Task(TaskState):
    def __init__(self, task_id: str, task_type: str, max_retries: int = 3) -> None:
        super().__init__(task_id, task_type)
        self.max_retries = max_retries

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "status": self.status.value,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "error": self.error,
        }
