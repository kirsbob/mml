from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.nav_repository import NavHistoryRepository
from src.trading.engine import TradingEngine
from src.trading.models import SimulatedAccount, SimulatedPosition
from src.trading.repositories import (
    SimulatedAccountRepository,
    SimulatedOrderRepository,
    SimulatedPositionRepository,
)


@pytest.fixture
async def engine(db_session: AsyncSession) -> TradingEngine:
    return TradingEngine(
        SimulatedAccountRepository(db_session),
        SimulatedPositionRepository(db_session),
        SimulatedOrderRepository(db_session),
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
async def fund_with_nav(db_session: AsyncSession, fund: Fund) -> Fund:
    from datetime import date
    n = NavHistory(fund_id=fund.id, nav_date=date.today(), unit_nav=Decimal("2.0000"), accum_nav=Decimal("2.0000"))
    db_session.add(n)
    await db_session.commit()
    return fund


@pytest.mark.asyncio
async def test_get_or_create_account(engine: TradingEngine) -> None:
    acc = await engine.get_or_create_account(user_id=99)
    assert acc.id is not None
    assert acc.user_id == 99
    assert acc.cash_balance == Decimal("1000000")
    assert acc.initial_capital == Decimal("1000000")


@pytest.mark.asyncio
async def test_get_or_create_account_existing(engine: TradingEngine, db_session: AsyncSession) -> None:
    a = SimulatedAccount(user_id=100, cash_balance=Decimal("500000"))
    db_session.add(a)
    await db_session.commit()

    acc = await engine.get_or_create_account(user_id=100)
    assert acc.id == a.id
    assert acc.cash_balance == Decimal("500000")


@pytest.mark.asyncio
async def test_place_buy_order(engine: TradingEngine, fund_with_nav: Fund, db_session: AsyncSession) -> None:
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    assert result.success is True
    assert result.status == "filled"

    acc = await engine.get_or_create_account(user_id=1)
    expected = Decimal("1000000") - Decimal("100") * Decimal("2") * Decimal("1.001")
    assert acc.cash_balance == expected

    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is not None
    assert pos.shares == Decimal("100")
    assert pos.avg_cost == Decimal("2")


@pytest.mark.asyncio
async def test_place_sell_order(engine: TradingEngine, fund_with_nav: Fund) -> None:
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="sell", shares=Decimal("50"))
    assert result.success is True

    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is not None
    assert pos.shares == Decimal("50")


@pytest.mark.asyncio
async def test_sell_more_than_owned_rejected(engine: TradingEngine, fund_with_nav: Fund) -> None:
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("10"))
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="sell", shares=Decimal("999"))
    assert result.success is False
    assert result.status == "rejected"


@pytest.mark.asyncio
async def test_insufficient_cash_rejected(engine: TradingEngine, fund_with_nav: Fund) -> None:
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("999999999"))
    assert result.success is False
    assert result.status == "rejected"


@pytest.mark.asyncio
async def test_invalid_direction_rejected(engine: TradingEngine, fund_with_nav: Fund) -> None:
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="invalid", shares=Decimal("10"))
    assert result.success is False


@pytest.mark.asyncio
async def test_zero_shares_rejected(engine: TradingEngine, fund_with_nav: Fund) -> None:
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("0"))
    assert result.success is False


@pytest.mark.asyncio
async def test_no_nav_rejected(engine: TradingEngine, fund: Fund) -> None:
    result = await engine.place_order(user_id=1, fund_id=fund.id, direction="buy", shares=Decimal("10"))
    assert result.success is False


@pytest.mark.asyncio
async def test_cancel_order(engine: TradingEngine, fund_with_nav: Fund, db_session: AsyncSession) -> None:
    from src.trading.models import SimulatedOrder
    o = SimulatedOrder(user_id=1, fund_id=fund_with_nav.id, direction="buy", requested_shares=Decimal("10"), status="pending")
    db_session.add(o)
    await db_session.commit()

    ok = await engine.cancel_order(o.id, user_id=1)
    assert ok is True


@pytest.mark.asyncio
async def test_cancel_wrong_user(engine: TradingEngine, fund_with_nav: Fund, db_session: AsyncSession) -> None:
    from src.trading.models import SimulatedOrder
    o = SimulatedOrder(user_id=2, fund_id=fund_with_nav.id, direction="buy", requested_shares=Decimal("10"), status="pending")
    db_session.add(o)
    await db_session.commit()

    ok = await engine.cancel_order(o.id, user_id=1)
    assert ok is False


@pytest.mark.asyncio
async def test_get_positions(engine: TradingEngine, fund_with_nav: Fund) -> None:
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    positions = await engine.get_positions(1)
    assert len(positions) == 1
    assert positions[0]["shares"] == 100.0
    assert positions[0]["avg_cost"] == 2.0


@pytest.mark.asyncio
async def test_portfolio_summary(engine: TradingEngine, fund_with_nav: Fund) -> None:
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    summary = await engine.get_portfolio_summary(1)
    assert summary.position_count == 1
    assert summary.account["cash_balance"] < 1_000_000
    assert summary.account["total_value"] == pytest.approx(1_000_000 - 200 * 0.001, rel=1e-3)


@pytest.mark.asyncio
async def test_place_limit_order(engine: TradingEngine, fund_with_nav: Fund) -> None:
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="buy",
        shares=Decimal("50"), order_type="limit", limit_price=Decimal("2.00"),
    )
    assert result.success is True
    assert result.status == "filled"
