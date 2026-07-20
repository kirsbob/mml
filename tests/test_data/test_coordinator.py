from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.data.base import FundData, NavData
from src.data.coordinator import DataCoordinator
from src.data.exceptions import DataNotFoundError
from src.models.fund import Fund, FundStatus, FundType
from src.models.market import MarketIndex, MarketIndexHistory
from src.models.nav import NavHistory
from src.repository.fund_repository import FundRepository
from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.repository.nav_repository import NavHistoryRepository


@pytest.fixture
async def repos(db_session: AsyncSession):
    return (
        FundRepository(db_session),
        NavHistoryRepository(db_session),
        MarketIndexRepository(db_session),
        MarketIndexHistoryRepository(db_session),
    )


def _make_mock_source():
    s = AsyncMock()
    s.name = "mock"
    s.fetch_fund_list = AsyncMock(return_value=[
        FundData(code="110011", name="易方达中小盘", fund_type="mixed", company="易方达基金"),
        FundData(code="110022", name="易方达消费", fund_type="stock", company="易方达基金"),
    ])
    s.fetch_fund_nav = AsyncMock(return_value=[
        NavData(code="110011", nav_date=date(2024, 1, 5), unit_nav=Decimal("1.2345"), accum_nav=Decimal("2.3456")),
    ])
    s.fetch_market_indices = AsyncMock(return_value=[
        {"code": "000001", "name": "上证指数", "exchange": "上海证券交易所", "category": "综合指数"},
    ])
    s.fetch_index_history = AsyncMock(return_value=[
        {"code": "000001", "trade_date": date(2024, 1, 5), "open_price": Decimal("2950"), "close_price": Decimal("2965")},
    ])
    return s


@pytest.mark.asyncio
async def test_collect_all_funds(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_all_funds()
    assert result.success == 2
    assert result.failed == 0
    funds = await fund_repo.list_all()
    assert len(funds) == 2


@pytest.mark.asyncio
async def test_collect_all_funds_skip_duplicate(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await fund_repo.add(Fund(code="110011", name="Existing", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_all_funds()
    assert result.success == 2
    funds = await fund_repo.list_all()
    assert len(funds) == 2


@pytest.mark.asyncio
async def test_collect_fund_nav(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await fund_repo.add(Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_fund_nav("110011")
    assert result.success == 1
    navs = await nav_repo.list_by_fund(1)
    assert len(navs) == 1
    assert navs[0].unit_nav == Decimal("1.2345")


@pytest.mark.asyncio
async def test_collect_fund_nav_not_found(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_fund_nav("999999")
    assert result.success == 0
    assert len(result.errors) > 0


@pytest.mark.asyncio
async def test_collect_all_indices(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_all_indices()
    assert result.success == 1
    indices = await idx_repo.list_all()
    assert len(indices) == 1
    assert indices[0].code == "000001"


@pytest.mark.asyncio
async def test_collect_index_history(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await idx_repo.add(MarketIndex(code="000001", name="上证指数"))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source])
    result = await coordinator.collect_index_history("000001")
    assert result.success == 1
    history = await idx_hist_repo.list_by_index(1)
    assert len(history) == 1
    assert history[0].close_price == Decimal("2965")


@pytest.mark.asyncio
async def test_source_error_handling(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    bad_source = AsyncMock()
    bad_source.name = "bad"
    bad_source.fetch_fund_list = AsyncMock(side_effect=Exception("Network error"))
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[bad_source])
    result = await coordinator.collect_all_funds()
    assert result.success == 0
    assert len(result.errors) > 0


@pytest.mark.asyncio
async def test_collect_all_navs_concurrent(repos, session_factory) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await fund_repo.add(Fund(code="110011", name="F1", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))
    await fund_repo.add(Fund(code="110022", name="F2", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(
        fund_repo, nav_repo, idx_repo, idx_hist_repo,
        sources=[mock_source], session_factory=session_factory,
    )
    results = await coordinator.collect_all_navs(concurrency=2)
    assert len(results) == 2


@pytest.mark.asyncio
async def test_collect_funds_with_standardization(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source], standardize=True)
    result = await coordinator.collect_all_funds()
    assert result.success == 2


@pytest.mark.asyncio
async def test_collect_nav_with_standardization(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await fund_repo.add(Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source], standardize=True)
    result = await coordinator.collect_fund_nav("110011")
    assert result.success == 1


@pytest.mark.asyncio
async def test_collect_index_history_with_standardization(repos) -> None:
    fund_repo, nav_repo, idx_repo, idx_hist_repo = repos
    await idx_repo.add(MarketIndex(code="000001", name="上证指数"))
    mock_source = _make_mock_source()
    coordinator = DataCoordinator(fund_repo, nav_repo, idx_repo, idx_hist_repo, sources=[mock_source], standardize=True)
    result = await coordinator.collect_index_history("000001")
    assert result.success == 1
