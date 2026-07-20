from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.analysis.base import AnalysisPeriod
from src.analysis.engine import AnalysisEngine
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.analysis_repository import FundAnalysisRepository
from src.repository.nav_repository import NavHistoryRepository


@pytest.fixture
async def fund(db_session: AsyncSession) -> Fund:
    repo = NavHistoryRepository(db_session)
    f = Fund(code="110011", name="Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)

    today = date.today()
    for i in range(100):
        nav = NavHistory(
            fund_id=f.id,
            nav_date=today - timedelta(days=99 - i),
            unit_nav=Decimal(str(1.0 + i * 0.01)),
            accum_nav=Decimal(str(1.0 + i * 0.01)),
            daily_return=Decimal("0.01"),
        )
        db_session.add(nav)
    await db_session.commit()
    return f


@pytest.mark.asyncio
async def test_engine_analyze_fund(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    result = await engine.analyze_fund(fund, AnalysisPeriod.YEAR)
    assert result.created is True
    assert result.metrics_count > 0
    assert len(result.errors) == 0


@pytest.mark.asyncio
async def test_engine_analyze_all_funds(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    results = await engine.analyze_all_funds([fund], AnalysisPeriod.YEAR)
    assert len(results) == 1
    assert results[0].created is True


@pytest.mark.asyncio
async def test_engine_creates_fund_analysis_record(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    await engine.analyze_fund(fund, AnalysisPeriod.YEAR)
    records = await analysis_repo.list_by_fund(fund.id)
    assert len(records) >= 1
    record = records[0]
    assert record.analysis_type == "deterministic"
    assert record.period == "1y"


@pytest.mark.asyncio
async def test_engine_insufficient_nav_data(db_session: AsyncSession) -> None:
    f = Fund(code="999999", name="No NAV", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)

    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    result = await engine.analyze_fund(f, AnalysisPeriod.YEAR)
    assert result.created is False
    assert len(result.errors) > 0


@pytest.mark.asyncio
async def test_engine_analyzer_failure_isolation(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    bad_analyzer = AsyncMock()
    bad_analyzer.name = "bad"
    bad_analyzer.analyze = AsyncMock(side_effect=ValueError("analyzer crashed"))
    engine = AnalysisEngine(nav_repo, analysis_repo, analyzers=[bad_analyzer])
    result = await engine.analyze_fund(fund, AnalysisPeriod.YEAR)
    assert result.created is True
    assert len(result.errors) == 1
    assert "bad" in result.errors[0]


@pytest.mark.asyncio
async def test_engine_max_period(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    result = await engine.analyze_fund(fund, AnalysisPeriod.MAX)
    assert result.created is True
    assert result.metrics_count > 0


@pytest.mark.asyncio
async def test_engine_all_funds_with_error(db_session: AsyncSession, fund: Fund) -> None:
    nav_repo = NavHistoryRepository(db_session)
    analysis_repo = FundAnalysisRepository(db_session)
    bad_fund = Fund(code="XXXXX", name="Bad", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(bad_fund)
    await db_session.commit()
    await db_session.refresh(bad_fund)
    engine = AnalysisEngine(nav_repo, analysis_repo)
    results = await engine.analyze_all_funds([bad_fund], AnalysisPeriod.YEAR)
    assert len(results) == 1
    assert results[0].created is False
    assert len(results[0].errors) > 0
