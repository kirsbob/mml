from __future__ import annotations

from sqlalchemy import and_, select

from src.models.holding import Holding, HoldingHistory
from src.repository.base import Repository


class HoldingRepository(Repository[Holding]):
    def _model(self) -> type[Holding]:
        return Holding

    async def get_by_user_and_fund(self, user_id: int, fund_id: int) -> Holding | None:
        result = await self._session.execute(
            select(Holding).where(
                and_(Holding.user_id == user_id, Holding.fund_id == fund_id)
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: int) -> list[Holding]:
        result = await self._session.execute(
            select(Holding).where(Holding.user_id == user_id)
        )
        return list(result.scalars().all())

    async def list_by_fund(self, fund_id: int) -> list[Holding]:
        result = await self._session.execute(
            select(Holding).where(Holding.fund_id == fund_id)
        )
        return list(result.scalars().all())


class HoldingHistoryRepository(Repository[HoldingHistory]):
    def _model(self) -> type[HoldingHistory]:
        return HoldingHistory

    async def list_by_user(self, user_id: int, limit: int = 50) -> list[HoldingHistory]:
        result = await self._session.execute(
            select(HoldingHistory)
            .where(HoldingHistory.user_id == user_id)
            .order_by(HoldingHistory.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_fund(self, fund_id: int, limit: int = 50) -> list[HoldingHistory]:
        result = await self._session.execute(
            select(HoldingHistory)
            .where(HoldingHistory.fund_id == fund_id)
            .order_by(HoldingHistory.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
