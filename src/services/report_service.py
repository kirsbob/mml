from __future__ import annotations

from src.repository.report_repository import ReportRepository
from src.services.cache_service import CacheService


class ReportService:
    def __init__(
        self,
        report_repo: ReportRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._report_repo = report_repo
        self._cache = cache or CacheService()

    async def get_report(self, report_id: int):
        r = await self._report_repo.get(report_id)
        return self._serialize(r) if r else None

    async def list_user_reports(self, user_id: int):
        rows = await self._report_repo.list_by_user(user_id)
        return [self._serialize(r) for r in rows]

    async def list_reports_by_type(self, report_type: str, limit: int = 10):
        rows = await self._report_repo.list_by_type(report_type, limit)
        return [self._serialize(r) for r in rows]

    async def get_latest_report(self, report_type: str):
        cache_key = f"report:latest:{report_type}"
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._report_repo.get_latest_by_type(report_type)
        if data:
            serialized = self._serialize(data)
            await self._cache.set(cache_key, serialized)
            return serialized
        return None

    async def create_report(self, report):
        return await self._report_repo.add(report)

    @staticmethod
    def _serialize(r) -> dict:
        return {
            "id": r.id,
            "user_id": r.user_id,
            "portfolio_id": r.portfolio_id,
            "report_type": r.report_type,
            "report_date": r.report_date.isoformat() if r.report_date else None,
            "title": r.title,
            "summary": r.summary,
            "content_markdown": r.content_markdown,
            "market_review": r.market_review,
            "fund_analysis": r.fund_analysis,
            "portfolio_analysis": r.portfolio_analysis,
            "risk_analysis": r.risk_analysis,
            "suggestions": r.suggestions,
            "generated_at": r.generated_at,
            "is_generated": r.is_generated,
        }
