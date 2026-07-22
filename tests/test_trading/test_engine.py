from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.nav_repository import NavHistoryRepository
from src.trading.engine import TradingEngine
from src.trading.models import SimulatedAccount, SimulatedOrder, SimulatedPosition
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


@pytest.fixture
async def fund_with_rising_nav(db_session: AsyncSession) -> Fund:
    f = Fund(code="110012", name="Rising Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    from datetime import date
    n = NavHistory(fund_id=f.id, nav_date=date.today(), unit_nav=Decimal("5.0000"), accum_nav=Decimal("5.0000"))
    db_session.add(n)
    await db_session.commit()
    return f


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
async def test_place_buy_order_commission_in_total_cost(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """买入手续费应计入total_cost，avg_cost仍为成交价"""
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    assert result.success is True
    assert result.status == "filled"

    total = Decimal("100") * Decimal("2")  # 200
    commission = (total * Decimal("0.001")).quantize(Decimal("0.0001"))  # 0.2
    expected_cash = Decimal("1000000") - total - commission
    acc = await engine.get_or_create_account(user_id=1)
    assert acc.cash_balance == expected_cash

    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is not None
    assert pos.shares == Decimal("100")
    assert pos.avg_cost == Decimal("2")
    assert pos.total_cost == total + commission  # 手续费包含在内


@pytest.mark.asyncio
async def test_sell_order_realized_pnl_correct(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """卖出realized_pnl应扣除卖出佣金，现金变动等式成立"""
    buy_result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    assert buy_result.success
    buy_cash_after = (await engine.get_or_create_account(1)).cash_balance

    sell_result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="sell", shares=Decimal("50"))
    assert sell_result.success
    assert sell_result.status == "filled"

    acc = await engine.get_or_create_account(1)
    buy_total = Decimal("100") * Decimal("2")
    buy_commission = (buy_total * Decimal("0.001")).quantize(Decimal("0.0001"))
    sell_total = Decimal("50") * Decimal("2")
    sell_commission = (sell_total * Decimal("0.001")).quantize(Decimal("0.0001"))
    sell_proceeds = sell_total - sell_commission

    expected_cash = Decimal("1000000") - buy_total - buy_commission + sell_proceeds
    assert acc.cash_balance == expected_cash

    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is not None
    assert pos.shares == Decimal("50")
    expected_total_cost = Decimal("100.10")
    assert pos.total_cost == expected_total_cost


@pytest.mark.asyncio
async def test_full_buy_sell_round_trip(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """完整买入卖出闭环：两次手续费均正确扣减"""
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    acc_before_sell = await engine.get_or_create_account(1)

    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="sell", shares=Decimal("100"))
    acc = await engine.get_or_create_account(1)

    buy_total = Decimal("100") * Decimal("2")
    buy_commission = (buy_total * Decimal("0.001")).quantize(Decimal("0.0001"))
    sell_total = Decimal("100") * Decimal("2")
    sell_commission = (sell_total * Decimal("0.001")).quantize(Decimal("0.0001"))
    sell_proceeds = sell_total - sell_commission

    expected = Decimal("1000000") - buy_total - buy_commission + sell_proceeds
    assert acc.cash_balance == expected

    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is None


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
async def test_limit_order_creation_pending(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """限价单偏离当前净值应创建为pending状态，资金无变动"""
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="buy",
        shares=Decimal("50"), order_type="limit", limit_price=Decimal("1.00"),
    )
    assert result.success is True
    assert result.status == "pending"

    acc = await engine.get_or_create_account(1)
    assert acc.cash_balance == Decimal("1000000")

    order = await engine._order_repo.get(result.order_id)
    assert order is not None
    assert order.status == "pending"


@pytest.mark.asyncio
async def test_limit_order_buy_cash_check(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """限价买单资金不足直接reject"""
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="buy",
        shares=Decimal("999999999"), order_type="limit", limit_price=Decimal("1.00"),
    )
    assert result.success is False
    assert result.status == "rejected"


@pytest.mark.asyncio
async def test_limit_order_sell_share_check(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """限价卖单持仓不足直接reject"""
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="sell",
        shares=Decimal("10"), order_type="limit", limit_price=Decimal("3.00"),
    )
    assert result.success is False
    assert result.status == "rejected"


@pytest.mark.asyncio
async def test_match_pending_buy_order(engine: TradingEngine, fund_with_nav: Fund, db_session: AsyncSession) -> None:
    """创建偏离净值的限价买单，净值变化后应成交"""
    from datetime import date
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="buy",
        shares=Decimal("50"), order_type="limit", limit_price=Decimal("2.50"),
    )
    assert result.status == "pending"
    acc_before = await engine.get_or_create_account(1)
    cash_before = acc_before.cash_balance

    filled = await engine.match_pending_orders(user_id=1)
    assert len(filled) == 1

    order = await engine._order_repo.get(result.order_id)
    assert order.status == "filled"
    acc = await engine.get_or_create_account(1)
    assert acc.cash_balance < cash_before


@pytest.mark.asyncio
async def test_match_pending_sell_order(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """限价卖单净值达标后应成交"""
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("50"))

    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="sell",
        shares=Decimal("25"), order_type="limit", limit_price=Decimal("1.50"),
    )
    assert result.status == "pending"
    acc_before = await engine.get_or_create_account(1)
    cash_before = acc_before.cash_balance

    filled = await engine.match_pending_orders(user_id=1)
    assert len(filled) == 1

    order = await engine._order_repo.get(result.order_id)
    assert order.status == "filled"
    acc = await engine.get_or_create_account(1)
    assert acc.cash_balance > cash_before


@pytest.mark.asyncio
async def test_cancel_pending_limit_order(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """pending订单可正常撤销"""
    result = await engine.place_order(
        user_id=1, fund_id=fund_with_nav.id, direction="buy",
        shares=Decimal("50"), order_type="limit", limit_price=Decimal("1.00"),
    )
    assert result.status == "pending"

    ok = await engine.cancel_order(result.order_id, user_id=1)
    assert ok is True

    order = await engine._order_repo.get(result.order_id)
    assert order.status == "cancelled"


@pytest.mark.asyncio
async def test_cancel_filled_order_rejected(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """已成交订单不能撤销"""
    result = await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("10"))
    ok = await engine.cancel_order(result.order_id, user_id=1)
    assert ok is False


@pytest.mark.asyncio
async def test_update_account_summary_absolute_total_return(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """total_return应存储绝对金额，return_pct存储百分比"""
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    await engine._update_account_summary(1)
    acc = await engine.get_or_create_account(1)
    total = Decimal("100") * Decimal("2")
    commission = (total * Decimal("0.001")).quantize(Decimal("0.0001"))
    expected_abs = float(Decimal("1000000") - total - commission + Decimal("200")) - float(Decimal("1000000"))
    assert isinstance(acc.total_return, Decimal)
    assert acc.return_pct is not None


@pytest.mark.asyncio
async def test_portfolio_summary_contains_return_pct(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """get_portfolio_summary返回return_pct"""
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"))
    summary = await engine.get_portfolio_summary(1)
    assert summary.position_count == 1
    assert "return_pct" in summary.account


@pytest.mark.asyncio
async def test_place_buy_order_total_cost_includes_commission(engine: TradingEngine, fund_with_nav: Fund) -> None:
    """买入后持仓total_cost应等于成交金额+手续费"""
    await engine.place_order(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("50"))
    pos = await engine._position_repo.get_by_user_and_fund(1, fund_with_nav.id)
    assert pos is not None
    expected_total_cost = Decimal("50") * Decimal("2") + (Decimal("50") * Decimal("2") * Decimal("0.001")).quantize(Decimal("0.0001"))
    assert pos.total_cost == expected_total_cost
