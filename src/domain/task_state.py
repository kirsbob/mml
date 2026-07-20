from __future__ import annotations

from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    RETRY = "retry"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskState:
    def __init__(self, task_id: str, task_type: str) -> None:
        self.task_id = task_id
        self.task_type = task_type
        self.status = TaskStatus.PENDING
        self.retry_count = 0
        self.max_retries = 3
        self.result: Any = None
        self.error: str | None = None

    def start(self) -> None:
        self.status = TaskStatus.RUNNING

    def complete(self, result: Any) -> None:
        self.status = TaskStatus.COMPLETED
        self.result = result

    def fail(self, error: str) -> None:
        if self.retry_count < self.max_retries:
            self.retry_count += 1
            self.status = TaskStatus.RETRY
        else:
            self.status = TaskStatus.FAILED
        self.error = error

    def cancel(self) -> None:
        self.status = TaskStatus.CANCELLED
