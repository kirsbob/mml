from __future__ import annotations

from sqlalchemy import select

from src.models.report import Report
from src.repository.base import Repository


class ReportRepository(Repository[Report]):
    def _model(self) -> type[Report]:
        return Report

    async def list_by_user(self, user_id: int) -> list[Report]:
        return await self.list(user_id=user_id)

    async def list_by_portfolio(self, portfolio_id: int) -> list[Report]:
        return await self.list(portfolio_id=portfolio_id)

    async def list_by_type(self, report_type: str, limit: int = 10) -> list[Report]:
        result = await self._session.execute(
            select(Report)
            .where(Report.report_type == report_type)
            .order_by(Report.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_latest_by_type(self, report_type: str) -> Report | None:
        result = await self._session.execute(
            select(Report)
            .where(Report.report_type == report_type)
            .order_by(Report.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
