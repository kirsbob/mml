from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.data.coordinator import DataCoordinator
from src.models.news import News
from src.repository.fund_repository import FundRepository
from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.news_repository import NewsRepository
from src.repository.announcement_repository import AnnouncementRepository


class MockFastSource:
    name = "mock"
    async def fetch_news(self, **kw): return []
    async def fetch_announcements(self, code): return []
    async def fetch_fund_list(self): return []
    async def fetch_fund_detail(self, code): return None
    async def fetch_fund_nav(self, code, **kw): return []
    async def fetch_market_indices(self): return []
    async def fetch_index_history(self, code, **kw): return []
    async def health_check(self): return True


def _make_coord(db: AsyncSession, news_repo=None, ann_repo=None) -> DataCoordinator:
    c = DataCoordinator(
        fund_repo=FundRepository(db),
        nav_repo=NavHistoryRepository(db),
        market_index_repo=MarketIndexRepository(db),
        market_history_repo=MarketIndexHistoryRepository(db),
        news_repo=news_repo or NewsRepository(db),
        announcement_repo=ann_repo or AnnouncementRepository(db),
    )
    c.sources = [MockFastSource()]
    return c


@pytest.mark.asyncio
async def test_collect_news_persists_to_db(db_session: AsyncSession) -> None:
    """采集空新闻列表不报错。"""
    news_repo = NewsRepository(db_session)
    coord = _make_coord(db_session, news_repo=news_repo)
    result = await coord.collect_news(keywords="基金", page_size=3)
    assert result.total == 0


@pytest.mark.asyncio
async def test_news_dedup_by_url(db_session: AsyncSession) -> None:
    """相同url的新闻不应重复入库。"""
    news_repo = NewsRepository(db_session)
    news = News(title="Test", url="http://test.com/dup", source="test")
    await news_repo.add(news)

    coord = _make_coord(db_session, news_repo=news_repo)

    class MockWithDup(MockFastSource):
        async def fetch_news(self, **kw):
            return [{"title": "Test", "url": "http://test.com/dup", "source": "test"}]

    coord.sources = [MockWithDup()]
    result = await coord.collect_news(keywords="test", page_size=5)
    assert result.success == 0
    assert result.failed == 1
    count = len(await news_repo.list_all())
    assert count == 1


@pytest.mark.asyncio
async def test_news_insert_dedup_ok(db_session: AsyncSession) -> None:
    """新url的新闻应成功入库。"""
    news_repo = NewsRepository(db_session)
    coord = _make_coord(db_session, news_repo=news_repo)

    class MockWithNew(MockFastSource):
        async def fetch_news(self, **kw):
            return [{"title": "New", "url": "http://test.com/new", "source": "test", "summary": "test body", "category": "基金"}]

    coord.sources = [MockWithNew()]
    result = await coord.collect_news(keywords="test", page_size=5)
    assert result.success == 1
    row = await news_repo.get_by_url("http://test.com/new")
    assert row is not None
    assert row.title == "New"


@pytest.mark.asyncio
async def test_announcement_dedup(db_session: AsyncSession) -> None:
    """相同fund_code+title的公告不应重复入库。"""
    ann_repo = AnnouncementRepository(db_session)
    from src.models.announcement import Announcement
    ann = Announcement(fund_code="000043", title="分红公告", announcement_type="公告")
    await ann_repo.add(ann)

    coord = _make_coord(db_session, ann_repo=ann_repo)

    class MockWithDupAnn(MockFastSource):
        async def fetch_announcements(self, code):
            return [{"title": "分红公告", "announcement_type": "公告"}]

    coord.sources = [MockWithDupAnn()]
    results = await coord.collect_announcements(["000043"])
    r = results[0]
    assert r.success == 0
    assert r.failed >= 1
    count = len(await ann_repo.list_all())
    assert count == 1
