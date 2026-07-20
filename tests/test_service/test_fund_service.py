from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.services.fund_service import FundService


@pytest.mark.asyncio
async def test_get_fund_by_code(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    nav_repo = NavHistoryRepository(db_session)
    service = FundService(fund_repo, nav_repo)

    fund = Fund(code="110011", name="易方达中小盘", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    await fund_repo.add(fund)

    fetched = await service.get_fund_by_code("110011")
    assert fetched is not None
    assert fetched.name == "易方达中小盘"


@pytest.mark.asyncio
async def test_search_funds(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    nav_repo = NavHistoryRepository(db_session)
    service = FundService(fund_repo, nav_repo)

    fund = Fund(code="110011", name="易方达中小盘混合", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    await fund_repo.add(fund)

    results = await service.search_funds("易方达")
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_get_nav_history(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    nav_repo = NavHistoryRepository(db_session)
    service = FundService(fund_repo, nav_repo)

    fund = await fund_repo.add(Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))

    today = date.today()
    for i in range(3):
        await nav_repo.add(NavHistory(fund_id=fund.id, nav_date=today - timedelta(days=i), unit_nav=1.0 + i * 0.1))

    navs = await service.get_nav_history(fund.id, limit=3)
    assert len(navs) == 3


@pytest.mark.asyncio
async def test_get_latest_nav(db_session: AsyncSession) -> None:
    fund_repo = FundRepository(db_session)
    nav_repo = NavHistoryRepository(db_session)
    service = FundService(fund_repo, nav_repo)

    fund = await fund_repo.add(Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))

    today = date.today()
    await nav_repo.add(NavHistory(fund_id=fund.id, nav_date=today, unit_nav=2.0))

    latest = await service.get_latest_nav(fund.id)
    assert latest is not None
    assert float(latest.unit_nav) == 2.0
