from __future__ import annotations

from sqlalchemy import select

from src.models.advice import AIAdvice, RebalanceAdvice
from src.repository.base import Repository


class AIAdviceRepository(Repository[AIAdvice]):
    def _model(self) -> type[AIAdvice]:
        return AIAdvice

    async def list_by_fund(self, fund_id: int) -> list[AIAdvice]:
        return await self.list(fund_id=fund_id)

    async def get_latest_by_fund(self, fund_id: int) -> AIAdvice | None:
        result = await self._session.execute(
            select(AIAdvice)
            .where(AIAdvice.fund_id == fund_id)
            .order_by(AIAdvice.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_by_type(self, advice_type: str) -> list[AIAdvice]:
        return await self.list(advice_type=advice_type)


class RebalanceAdviceRepository(Repository[RebalanceAdvice]):
    def _model(self) -> type[RebalanceAdvice]:
        return RebalanceAdvice

    async def list_by_portfolio(self, portfolio_id: int) -> list[RebalanceAdvice]:
        return await self.list(portfolio_id=portfolio_id)

    async def get_latest_by_portfolio(self, portfolio_id: int) -> RebalanceAdvice | None:
        result = await self._session.execute(
            select(RebalanceAdvice)
            .where(RebalanceAdvice.portfolio_id == portfolio_id)
            .order_by(RebalanceAdvice.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
