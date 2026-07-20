from __future__ import annotations

from sqlalchemy import select

from src.models.risk import RiskAlert, RiskRule
from src.repository.base import Repository


class RiskRuleRepository(Repository[RiskRule]):
    def _model(self) -> type[RiskRule]:
        return RiskRule

    async def list_by_user(self, user_id: int) -> list[RiskRule]:
        result = await self._session.execute(
            select(RiskRule).where(
                (RiskRule.user_id == user_id) | (RiskRule.user_id.is_(None))
            )
        )
        return list(result.scalars().all())

    async def list_global(self) -> list[RiskRule]:
        result = await self._session.execute(
            select(RiskRule).where(RiskRule.user_id.is_(None))
        )
        return list(result.scalars().all())

    async def list_enabled(self) -> list[RiskRule]:
        result = await self._session.execute(
            select(RiskRule).where(RiskRule.enabled == True)  # noqa: E712
        )
        return list(result.scalars().all())


class RiskAlertRepository(Repository[RiskAlert]):
    def _model(self) -> type[RiskAlert]:
        return RiskAlert

    async def list_by_user(self, user_id: int) -> list[RiskAlert]:
        return await self.list(user_id=user_id)

    async def list_unresolved(self, user_id: int) -> list[RiskAlert]:
        result = await self._session.execute(
            select(RiskAlert).where(
                RiskAlert.user_id == user_id,
                RiskAlert.is_resolved == False,  # noqa: E712
            )
        )
        return list(result.scalars().all())

    async def resolve(self, alert_id: int) -> bool:
        from datetime import datetime, timezone
        updated = await self.update_fields(
            alert_id,
            is_resolved=True,
            resolved_at=datetime.now(timezone.utc),
        )
        return updated is not None
