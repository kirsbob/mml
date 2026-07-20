from __future__ import annotations

from sqlalchemy import select

from src.models.announcement import Announcement
from src.repository.base import Repository


class AnnouncementRepository(Repository[Announcement]):
    def _model(self) -> type[Announcement]:
        return Announcement

    async def list_by_fund(self, fund_code: str) -> list[Announcement]:
        return await self.list(fund_code=fund_code)

    async def list_unanalyzed(self) -> list[Announcement]:
        result = await self._session.execute(
            select(Announcement).where(Announcement.is_analyzed == False)  # noqa: E712
        )
        return list(result.scalars().all())

    async def list_by_type(self, announcement_type: str) -> list[Announcement]:
        return await self.list(announcement_type=announcement_type)
