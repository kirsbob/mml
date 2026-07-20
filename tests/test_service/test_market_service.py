from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.market import MarketIndex, MarketIndexHistory
from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.services.market_service import MarketService


@pytest.mark.asyncio
async def test_get_index_by_code(db_session: AsyncSession) -> None:
    index_repo = MarketIndexRepository(db_session)
    history_repo = MarketIndexHistoryRepository(db_session)
    service = MarketService(index_repo, history_repo)

    idx = MarketIndex(code="000001", name="上证指数", exchange="SSE")
    await index_repo.add(idx)

    fetched = await service.get_index_by_code("000001")
    assert fetched is not None
    assert fetched.name == "上证指数"


@pytest.mark.asyncio
async def test_get_index_history(db_session: AsyncSession) -> None:
    index_repo = MarketIndexRepository(db_session)
    history_repo = MarketIndexHistoryRepository(db_session)
    service = MarketService(index_repo, history_repo)

    idx = await index_repo.add(MarketIndex(code="000001", name="上证指数"))

    today = date.today()
    for i in range(3):
        await history_repo.add(
            MarketIndexHistory(index_id=idx.id, trade_date=today - timedelta(days=i), close_price=3000 + i)
        )

    history = await service.get_index_history(idx.id, limit=3)
    assert len(history) == 3


@pytest.mark.asyncio
async def test_get_latest_market_data(db_session: AsyncSession) -> None:
    index_repo = MarketIndexRepository(db_session)
    history_repo = MarketIndexHistoryRepository(db_session)
    service = MarketService(index_repo, history_repo)

    idx = await index_repo.add(MarketIndex(code="000001", name="上证指数"))

    today = date.today()
    yesterday = today - timedelta(days=1)
    await history_repo.add(MarketIndexHistory(index_id=idx.id, trade_date=yesterday, close_price=3000))
    await history_repo.add(MarketIndexHistory(index_id=idx.id, trade_date=today, close_price=3100))

    latest = await service.get_latest_market_data(idx.id)
    assert latest is not None
    assert latest.trade_date == today
