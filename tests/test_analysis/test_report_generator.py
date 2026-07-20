from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.analysis.rebalance_engine import RebalanceEngine
from src.analysis.report_generator import ReportGenerator
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.models.portfolio import Portfolio, PortfolioFund
from src.models.report import Report
from src.models.risk import RiskAlert
from src.repository.analysis_repository import FundAnalysisRepository
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.portfolio_repository import PortfolioFundRepository, PortfolioRepository
from src.repository.report_repository import ReportRepository
from src.repository.risk_repository import RiskAlertRepository


@pytest.fixture
async def generator(db_session: AsyncSession) -> ReportGenerator:
    return ReportGenerator(
        ReportRepository(db_session),
        FundRepository(db_session),
        FundAnalysisRepository(db_session),
        PortfolioRepository(db_session),
        PortfolioFundRepository(db_session),
        RiskAlertRepository(db_session),
        RebalanceEngine(FundRepository(db_session), NavHistoryRepository(db_session)),
        NavHistoryRepository(db_session),
    )


@pytest.fixture
async def fund(db_session: AsyncSession) -> Fund:
    f = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    return f


@pytest.fixture
async def portfolio(db_session: AsyncSession, fund: Fund) -> Portfolio:
    p = Portfolio(user_id=1, name="My Portfolio", is_active=True)
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)

    pf = PortfolioFund(
        portfolio_id=p.id, fund_id=fund.id,
        target_pct=Decimal("0.60"), current_pct=Decimal("0.55"),
        lower_bound=Decimal("0.50"), upper_bound=Decimal("0.70"),
    )
    db_session.add(pf)
    await db_session.commit()
    await db_session.refresh(pf)
    return p


@pytest.mark.asyncio
async def test_generate_daily_report(generator: ReportGenerator, db_session: AsyncSession, portfolio: Portfolio) -> None:
    report = await generator.generate_daily_report(user_id=1, portfolio_id=portfolio.id)
    assert report.id is not None
    assert report.report_type == "daily"
    assert report.title is not None
    assert report.content_markdown is not None
    assert "市场回顾" in report.content_markdown
    assert "基金分析" in report.content_markdown
    assert report.is_generated is True
    # verify persisted
    fetched = await db_session.get(Report, report.id)
    assert fetched is not None
    assert fetched.report_type == "daily"


@pytest.mark.asyncio
async def test_generate_weekly_report(generator: ReportGenerator, portfolio: Portfolio) -> None:
    report = await generator.generate_weekly_report(user_id=1, portfolio_id=portfolio.id)
    assert report.report_type == "weekly"
    assert report.suggestions is not None
    assert "下阶段建议" in report.content_markdown


@pytest.mark.asyncio
async def test_generate_monthly_report(generator: ReportGenerator, portfolio: Portfolio) -> None:
    report = await generator.generate_monthly_report(user_id=1, portfolio_id=portfolio.id)
    assert report.report_type == "monthly"
    assert report.suggestions is not None


@pytest.mark.asyncio
async def test_daily_report_no_funds(generator: ReportGenerator, db_session: AsyncSession) -> None:
    p = Portfolio(user_id=2, name="Empty", is_active=True)
    db_session.add(p)
    await db_session.commit()
    report = await generator.generate_daily_report(user_id=2, portfolio_id=p.id)
    assert report.id is not None
    assert "暂无基金" in report.fund_analysis


@pytest.mark.asyncio
async def test_weekly_with_risk_alerts(generator: ReportGenerator, db_session: AsyncSession, fund: Fund, portfolio: Portfolio) -> None:
    alert = RiskAlert(
        user_id=1, alert_type="max_drawdown", severity="error",
        title="Max drawdown exceeded", description="Test alert",
    )
    db_session.add(alert)
    await db_session.commit()

    report = await generator.generate_weekly_report(user_id=1, portfolio_id=portfolio.id)
    assert "风控告警" in report.content_markdown


@pytest.mark.asyncio
async def test_generate_multiple_reports(generator: ReportGenerator, portfolio: Portfolio) -> None:
    r1 = await generator.generate_daily_report(user_id=1, portfolio_id=portfolio.id)
    r2 = await generator.generate_daily_report(user_id=1, portfolio_id=portfolio.id)
    assert r1.id != r2.id
    assert r1.report_type == r2.report_type == "daily"
