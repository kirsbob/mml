from __future__ import annotations

from datetime import date

from sqlalchemy import and_, select

from src.models.nav import NavHistory
from src.repository.base import Repository


class NavHistoryRepository(Repository[NavHistory]):
    def _model(self) -> type[NavHistory]:
        return NavHistory

    async def get_by_fund_and_date(self, fund_id: int, nav_date: date) -> NavHistory | None:
        result = await self._session.execute(
            select(NavHistory).where(
                and_(NavHistory.fund_id == fund_id, NavHistory.nav_date == nav_date)
            )
        )
        return result.scalar_one_or_none()

    async def list_by_fund(self, fund_id: int, limit: int = 100) -> list[NavHistory]:
        result = await self._session.execute(
            select(NavHistory)
            .where(NavHistory.fund_id == fund_id)
            .order_by(NavHistory.nav_date.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_date_range(self, fund_id: int, start: date, end: date) -> list[NavHistory]:
        result = await self._session.execute(
            select(NavHistory)
            .where(
                and_(
                    NavHistory.fund_id == fund_id,
                    NavHistory.nav_date >= start,
                    NavHistory.nav_date <= end,
                )
            )
            .order_by(NavHistory.nav_date.asc())
        )
        return list(result.scalars().all())

    async def get_latest_nav(self, fund_id: int) -> NavHistory | None:
        result = await self._session.execute(
            select(NavHistory)
            .where(NavHistory.fund_id == fund_id)
            .order_by(NavHistory.nav_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def delete_by_fund(self, fund_id: int) -> int:
        return await self.delete_many(fund_id=fund_id)
