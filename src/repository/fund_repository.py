from __future__ import annotations

from sqlalchemy import select

from src.models.fund import Fund
from src.repository.base import Repository


class FundRepository(Repository[Fund]):
    def _model(self) -> type[Fund]:
        return Fund

    async def get_by_code(self, code: str) -> Fund | None:
        result = await self._session.execute(select(Fund).where(Fund.code == code))
        return result.scalar_one_or_none()

    async def search(self, keyword: str, limit: int = 20) -> list[Fund]:
        stmt = (
            select(Fund)
            .where(Fund.name.ilike(f"%{keyword}%") | Fund.code.ilike(f"%{keyword}%"))
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_type(self, fund_type: str) -> list[Fund]:
        return await self.list(fund_type=fund_type)

    async def list_active(self) -> list[Fund]:
        return await self.list(status="active")
