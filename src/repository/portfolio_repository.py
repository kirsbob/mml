from __future__ import annotations

from sqlalchemy import select

from src.models.portfolio import Portfolio, PortfolioFund
from src.repository.base import Repository


class PortfolioRepository(Repository[Portfolio]):
    def _model(self) -> type[Portfolio]:
        return Portfolio

    async def list_by_user(self, user_id: int) -> list[Portfolio]:
        return await self.list(user_id=user_id)

    async def list_active_by_user(self, user_id: int) -> list[Portfolio]:
        result = await self._session.execute(
            select(Portfolio).where(
                Portfolio.user_id == user_id, Portfolio.is_active == True  # noqa: E712
            )
        )
        return list(result.scalars().all())


class PortfolioFundRepository(Repository[PortfolioFund]):
    def _model(self) -> type[PortfolioFund]:
        return PortfolioFund

    async def list_by_portfolio(self, portfolio_id: int) -> list[PortfolioFund]:
        return await self.list(portfolio_id=portfolio_id)

    async def get_by_portfolio_and_fund(self, portfolio_id: int, fund_id: int) -> PortfolioFund | None:
        result = await self._session.execute(
            select(PortfolioFund).where(
                PortfolioFund.portfolio_id == portfolio_id,
                PortfolioFund.fund_id == fund_id,
            )
        )
        return result.scalar_one_or_none()
