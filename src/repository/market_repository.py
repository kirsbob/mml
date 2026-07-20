from __future__ import annotations

from datetime import date

from sqlalchemy import and_, select

from src.models.market import MarketIndex, MarketIndexHistory
from src.repository.base import Repository


class MarketIndexRepository(Repository[MarketIndex]):
    def _model(self) -> type[MarketIndex]:
        return MarketIndex

    async def get_by_code(self, code: str) -> MarketIndex | None:
        result = await self._session.execute(select(MarketIndex).where(MarketIndex.code == code))
        return result.scalar_one_or_none()

    async def search(self, keyword: str) -> list[MarketIndex]:
        result = await self._session.execute(
            select(MarketIndex).where(
                MarketIndex.name.ilike(f"%{keyword}%") | MarketIndex.code.ilike(f"%{keyword}%")
            )
        )
        return list(result.scalars().all())


class MarketIndexHistoryRepository(Repository[MarketIndexHistory]):
    def _model(self) -> type[MarketIndexHistory]:
        return MarketIndexHistory

    async def list_by_index(self, index_id: int, limit: int = 100) -> list[MarketIndexHistory]:
        result = await self._session.execute(
            select(MarketIndexHistory)
            .where(MarketIndexHistory.index_id == index_id)
            .order_by(MarketIndexHistory.trade_date.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_date_range(self, index_id: int, start: date, end: date) -> list[MarketIndexHistory]:
        result = await self._session.execute(
            select(MarketIndexHistory)
            .where(
                and_(
                    MarketIndexHistory.index_id == index_id,
                    MarketIndexHistory.trade_date >= start,
                    MarketIndexHistory.trade_date <= end,
                )
            )
            .order_by(MarketIndexHistory.trade_date.asc())
        )
        return list(result.scalars().all())

    async def get_by_index_and_date(self, index_id: int, trade_date: date) -> MarketIndexHistory | None:
        result = await self._session.execute(
            select(MarketIndexHistory).where(
                and_(
                    MarketIndexHistory.index_id == index_id,
                    MarketIndexHistory.trade_date == trade_date,
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_latest(self, index_id: int) -> MarketIndexHistory | None:
        result = await self._session.execute(
            select(MarketIndexHistory)
            .where(MarketIndexHistory.index_id == index_id)
            .order_by(MarketIndexHistory.trade_date.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
