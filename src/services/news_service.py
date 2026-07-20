from __future__ import annotations

from src.repository.news_repository import NewsAnalysisRepository, NewsRepository
from src.services.cache_service import CacheService


class NewsService:
    def __init__(
        self,
        news_repo: NewsRepository,
        analysis_repo: NewsAnalysisRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._news_repo = news_repo
        self._analysis_repo = analysis_repo
        self._cache = cache or CacheService()

    async def get_news(self, news_id: int):
        return await self._news_repo.get(news_id)

    async def search_news(self, keyword: str, limit: int = 20):
        return await self._news_repo.search(keyword, limit)

    async def list_recent_news(self, limit: int = 20):
        cache_key = f"news:recent:{limit}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._news_repo.list_all()
        data = sorted(data, key=lambda x: x.created_at, reverse=True)[:limit]
        await self._cache.set(cache_key, [{"id": n.id, "title": n.title, "source": n.source} for n in data])
        return data

    async def list_unanalyzed_news(self):
        return await self._news_repo.list_unanalyzed()

    async def get_analysis(self, news_id: int):
        return await self._analysis_repo.list(news_id=news_id)
