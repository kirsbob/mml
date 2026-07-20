from __future__ import annotations

from src.repository.analysis_repository import (
    FundAnalysisRepository,
    MacroAnalysisRepository,
    MarketAnalysisRepository,
)
from src.repository.fund_repository import FundRepository
from src.services.cache_service import CacheService


class AnalysisService:
    def __init__(
        self,
        fund_analysis_repo: FundAnalysisRepository,
        market_analysis_repo: MarketAnalysisRepository,
        macro_analysis_repo: MacroAnalysisRepository,
        fund_repo: FundRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._fund_analysis_repo = fund_analysis_repo
        self._market_analysis_repo = market_analysis_repo
        self._macro_analysis_repo = macro_analysis_repo
        self._fund_repo = fund_repo
        self._cache = cache or CacheService()

    async def get_fund_analysis(self, fund_id: int):
        cache_key = f"analysis:fund:{fund_id}:latest"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._fund_analysis_repo.get_latest_by_fund(fund_id)
        if data:
            await self._cache.set(cache_key, {"id": data.id, "score": float(data.sharpe) if data.sharpe else None})
        return data

    async def list_fund_analysis(self, fund_id: int):
        return await self._fund_analysis_repo.list_by_fund(fund_id)

    async def get_market_analysis(self, analysis_type: str = "daily"):
        cache_key = f"analysis:market:{analysis_type}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._market_analysis_repo.get_latest(analysis_type)
        if data:
            await self._cache.set(cache_key, {"id": data.id, "type": data.analysis_type})
        return data

    async def get_macro_analysis(self, analysis_type: str = "daily"):
        cache_key = f"analysis:macro:{analysis_type}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._macro_analysis_repo.get_latest(analysis_type)
        if data:
            await self._cache.set(cache_key, {"id": data.id, "type": data.analysis_type})
        return data
