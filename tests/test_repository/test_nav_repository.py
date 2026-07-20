from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository


@pytest.mark.asyncio
async def test_nav_crud(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    fund = await fund_repo.add(Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))

    nav_repo = NavHistoryRepository(db_session)
    nav = NavHistory(fund_id=fund.id, nav_date=date.today(), unit_nav=1.2345)
    created = await nav_repo.add(nav)
    assert created.id > 0

    fetched = await nav_repo.get(created.id)
    assert fetched is not None
    assert float(fetched.unit_nav) == 1.2345


@pytest.mark.asyncio
async def test_list_by_fund(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    fund = await fund_repo.add(Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))

    nav_repo = NavHistoryRepository(db_session)
    today = date.today()
    for i in range(5):
        nav = NavHistory(fund_id=fund.id, nav_date=today - timedelta(days=i), unit_nav=1.0 + i * 0.1)
        await nav_repo.add(nav)

    navs = await nav_repo.list_by_fund(fund.id, limit=3)
    assert len(navs) == 3


@pytest.mark.asyncio
async def test_get_latest_nav(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    fund = await fund_repo.add(Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))

    nav_repo = NavHistoryRepository(db_session)
    today = date.today()
    nav1 = NavHistory(fund_id=fund.id, nav_date=today - timedelta(days=1), unit_nav=1.0)
    nav2 = NavHistory(fund_id=fund.id, nav_date=today, unit_nav=1.1)
    await nav_repo.add_all([nav1, nav2])

    latest = await nav_repo.get_latest_nav(fund.id)
    assert latest is not None
    assert latest.nav_date == today
