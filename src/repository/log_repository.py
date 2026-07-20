from __future__ import annotations

from typing import Any

from sqlalchemy import select

from src.models.log import SystemLog
from src.repository.base import Repository


class SystemLogRepository(Repository[SystemLog]):
    def _model(self) -> type[SystemLog]:
        return SystemLog

    async def list_by_module(self, module: str, limit: int = 50) -> list[SystemLog]:
        result = await self._session.execute(
            select(SystemLog)
            .where(SystemLog.module == module)
            .order_by(SystemLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_level(self, level: str, limit: int = 50) -> list[SystemLog]:
        result = await self._session.execute(
            select(SystemLog)
            .where(SystemLog.level == level)
            .order_by(SystemLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_recent(self, limit: int = 100) -> list[SystemLog]:
        result = await self._session.execute(
            select(SystemLog).order_by(SystemLog.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def log(
        self,
        level: str,
        module: str,
        action: str,
        message: str | None = None,
        detail: str | None = None,
        user_id: int | None = None,
        ip_address: str | None = None,
        duration_ms: int | None = None,
    ) -> SystemLog:
        entry = SystemLog(
            level=level,
            module=module,
            action=action,
            message=message,
            detail=detail,
            user_id=user_id,
            ip_address=ip_address,
            duration_ms=duration_ms,
        )
        return await self.add(entry)
