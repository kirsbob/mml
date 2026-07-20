from __future__ import annotations

from datetime import date

from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.services.cache_service import CacheService


class MarketService:
    def __init__(
        self,
        index_repo: MarketIndexRepository,
        history_repo: MarketIndexHistoryRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._index_repo = index_repo
        self._history_repo = history_repo
        self._cache = cache or CacheService()

    async def get_index(self, index_id: int):
        return await self._index_repo.get(index_id)

    async def get_index_by_code(self, code: str):
        return await self._index_repo.get_by_code(code)

    async def search_indices(self, keyword: str):
        return await self._index_repo.search(keyword)

    async def list_indices(self):
        return await self._index_repo.list_all()

    async def get_index_history(self, index_id: int, limit: int = 100):
        cache_key = f"index:{index_id}:history:{limit}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._history_repo.list_by_index(index_id, limit)
        await self._cache.set(cache_key, [self._serialize(d) for d in data])
        return data

    async def get_index_history_range(self, index_id: int, start: date, end: date):
        return await self._history_repo.list_by_date_range(index_id, start, end)

    async def get_latest_market_data(self, index_id: int):
        cache_key = f"index:{index_id}:latest"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._history_repo.get_latest(index_id)
        if data:
            await self._cache.set(cache_key, self._serialize(data), ttl=60)
        return data

    def _serialize(self, record) -> dict:
        return {
            "id": record.id,
            "index_id": record.index_id,
            "trade_date": record.trade_date.isoformat() if record.trade_date else None,
            "close_price": float(record.close_price) if record.close_price else None,
            "change_pct": float(record.change_pct) if record.change_pct else None,
            "pe": float(record.pe) if record.pe else None,
            "pb": float(record.pb) if record.pb else None,
        }
