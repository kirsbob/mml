from __future__ import annotations

from src.repository.holding_repository import HoldingRepository, HoldingHistoryRepository
from src.repository.portfolio_repository import PortfolioFundRepository, PortfolioRepository
from src.services.cache_service import CacheService


class PortfolioService:
    def __init__(
        self,
        portfolio_repo: PortfolioRepository,
        portfolio_fund_repo: PortfolioFundRepository,
        holding_repo: HoldingRepository,
        holding_history_repo: HoldingHistoryRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._portfolio_repo = portfolio_repo
        self._portfolio_fund_repo = portfolio_fund_repo
        self._holding_repo = holding_repo
        self._holding_history_repo = holding_history_repo
        self._cache = cache or CacheService()

    async def get_portfolio(self, portfolio_id: int):
        return await self._portfolio_repo.get(portfolio_id)

    async def list_user_portfolios(self, user_id: int):
        return await self._portfolio_repo.list_by_user(user_id)

    async def create_portfolio(self, portfolio):
        return await self._portfolio_repo.add(portfolio)

    async def get_portfolio_funds(self, portfolio_id: int):
        return await self._portfolio_fund_repo.list_by_portfolio(portfolio_id)

    async def get_user_holdings(self, user_id: int):
        return await self._holding_repo.list_by_user(user_id)

    async def get_holding(self, user_id: int, fund_id: int):
        return await self._holding_repo.get_by_user_and_fund(user_id, fund_id)

    async def get_holding_history(self, user_id: int, limit: int = 50):
        return await self._holding_history_repo.list_by_user(user_id, limit)
