from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.analysis.rebalance_engine import RebalanceEngine
from src.models.fund import Fund, FundStatus, FundType
from src.models.portfolio import Portfolio, PortfolioFund
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository


@pytest.fixture
async def repos(db_session: AsyncSession) -> tuple[FundRepository, NavHistoryRepository]:
    return FundRepository(db_session), NavHistoryRepository(db_session)


@pytest.fixture
async def engine(repos) -> RebalanceEngine:
    fund_repo, nav_repo = repos
    return RebalanceEngine(fund_repo, nav_repo)


@pytest.fixture
async def fund(db_session: AsyncSession) -> Fund:
    f = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    return f


def _make_pf(fund: Fund, target: float, current: float, lower: float | None = None, upper: float | None = None) -> PortfolioFund:
    return PortfolioFund(
        fund_id=fund.id,
        fund=fund,
        target_pct=Decimal(str(target)),
        current_pct=Decimal(str(current)),
        lower_bound=Decimal(str(lower)) if lower is not None else None,
        upper_bound=Decimal(str(upper)) if upper is not None else None,
    )


@pytest.mark.asyncio
async def test_no_funds_returns_empty(engine: RebalanceEngine) -> None:
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Empty"), pfunds=[])
    assert suggestion.total_trades == 0
    assert len(suggestion.actions) == 0


@pytest.mark.asyncio
async def test_hold_within_threshold(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.51)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.05"))
    assert suggestion.total_trades == 0


@pytest.mark.asyncio
async def test_buy_when_below_threshold(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.40)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.05"))
    assert suggestion.total_trades == 1
    assert suggestion.actions[0].action == "buy"


@pytest.mark.asyncio
async def test_sell_when_above_threshold(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.65)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.05"))
    assert suggestion.total_trades == 1
    assert suggestion.actions[0].action == "sell"


@pytest.mark.asyncio
async def test_below_lower_bound_triggers_buy(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.45, lower=0.48, upper=0.55)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.03"))
    assert suggestion.total_trades == 1
    assert suggestion.actions[0].action == "buy"
    assert "lower bound" in suggestion.actions[0].reason.lower()


@pytest.mark.asyncio
async def test_above_upper_bound_triggers_sell(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.58, lower=0.45, upper=0.55)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.03"))
    assert suggestion.total_trades == 1
    assert suggestion.actions[0].action == "sell"
    assert "upper bound" in suggestion.actions[0].reason.lower()


@pytest.mark.asyncio
async def test_full_rebalance(engine: RebalanceEngine, fund: Fund) -> None:
    pf = _make_pf(fund, 0.50, 0.55)
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Test"), pfunds=[pf], threshold=Decimal("0.01"), method="full")
    assert suggestion.total_trades == 1
    assert suggestion.actions[0].action == "sell"
    assert "full" in suggestion.actions[0].reason.lower()


@pytest.mark.asyncio
async def test_analyze_portfolio_empty(engine: RebalanceEngine) -> None:
    snapshot = await engine.analyze_portfolio(Portfolio(user_id=1, name="Empty"))
    assert snapshot.fund_count == 0


@pytest.mark.asyncio
async def test_multiple_funds_mixed_actions(engine: RebalanceEngine, db_session: AsyncSession) -> None:
    f1 = Fund(code="110011", name="F1", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    f2 = Fund(code="110022", name="F2", fund_type=FundType.STOCK, status=FundStatus.ACTIVE)
    db_session.add_all([f1, f2])
    await db_session.commit()
    pfs = [
        _make_pf(f1, 0.50, 0.55),
        _make_pf(f2, 0.50, 0.40),
    ]
    suggestion = await engine.suggest_rebalance(Portfolio(user_id=1, name="Multi"), pfunds=pfs, threshold=Decimal("0.03"))
    assert suggestion.total_trades == 2
    actions = {a.action for a in suggestion.actions}
    assert actions == {"buy", "sell"}
