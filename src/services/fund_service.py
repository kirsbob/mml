from __future__ import annotations

from datetime import date
from decimal import Decimal

from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.services.cache_service import CacheService


class FundService:
    def __init__(
        self,
        fund_repo: FundRepository,
        nav_repo: NavHistoryRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._fund_repo = fund_repo
        self._nav_repo = nav_repo
        self._cache = cache or CacheService()

    async def get_fund(self, fund_id: int):
        return await self._fund_repo.get(fund_id)

    async def get_fund_by_code(self, code: str):
        return await self._fund_repo.get_by_code(code)

    async def search_funds(self, keyword: str, limit: int = 20):
        return await self._fund_repo.search(keyword, limit)

    async def list_funds(self, fund_type: str | None = None):
        if fund_type:
            return await self._fund_repo.list_by_type(fund_type)
        return await self._fund_repo.list_all()

    async def get_nav_history(self, fund_id: int, limit: int = 100):
        cache_key = f"nav:{fund_id}:last:{limit}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._nav_repo.list_by_fund(fund_id, limit)
        await self._cache.set(cache_key, [self._serialize_nav(n) for n in data])
        return data

    async def get_nav_by_date_range(self, fund_id: int, start: date, end: date):
        return await self._nav_repo.list_by_date_range(fund_id, start, end)

    async def get_latest_nav(self, fund_id: int):
        cache_key = f"nav:{fund_id}:latest"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._nav_repo.get_latest_nav(fund_id)
        if data:
            await self._cache.set(cache_key, self._serialize_nav(data), ttl=60)
        return data

    def _serialize_nav(self, nav) -> dict:
        return {
            "id": nav.id,
            "fund_id": nav.fund_id,
            "nav_date": nav.nav_date.isoformat() if nav.nav_date else None,
            "unit_nav": float(nav.unit_nav) if nav.unit_nav else None,
            "accum_nav": float(nav.accum_nav) if hasattr(nav, 'accum_nav') and nav.accum_nav else None,
            "daily_return": float(nav.daily_return) if nav.daily_return else None,
        }
