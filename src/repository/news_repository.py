from __future__ import annotations

from sqlalchemy import select

from src.models.news import News, NewsAnalysis
from src.repository.base import Repository


class NewsRepository(Repository[News]):
    def _model(self) -> type[News]:
        return News

    async def get_by_url(self, url: str) -> News | None:
        result = await self._session.execute(select(News).where(News.url == url))
        return result.scalar_one_or_none()

    async def search(self, keyword: str, limit: int = 20) -> list[News]:
        result = await self._session.execute(
            select(News)
            .where(News.title.ilike(f"%{keyword}%") | News.content.ilike(f"%{keyword}%"))
            .order_by(News.published_at.desc().nulls_last())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_unanalyzed(self) -> list[News]:
        result = await self._session.execute(
            select(News).where(News.is_analyzed == False)  # noqa: E712
        )
        return list(result.scalars().all())

    async def list_by_category(self, category: str, limit: int = 20) -> list[News]:
        result = await self._session.execute(
            select(News)
            .where(News.category == category)
            .order_by(News.published_at.desc().nulls_last())
            .limit(limit)
        )
        return list(result.scalars().all())


class NewsAnalysisRepository(Repository[NewsAnalysis]):
    def _model(self) -> type[NewsAnalysis]:
        return NewsAnalysis

    async def list_by_sentiment(self, sentiment: str) -> list[NewsAnalysis]:
        return await self.list(sentiment=sentiment)

    async def list_recent(self, limit: int = 20) -> list[NewsAnalysis]:
        result = await self._session.execute(
            select(NewsAnalysis).order_by(NewsAnalysis.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())
