from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.broker.manual import ManualBroker, PendingOrderRepository
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.nav_repository import NavHistoryRepository
from src.trading.engine import TradingEngine
from src.trading.models import SimulatedAccount
from src.trading.repositories import (
    SimulatedAccountRepository,
    SimulatedOrderRepository,
    SimulatedPositionRepository,
)


@pytest.fixture
async def broker(db_session: AsyncSession) -> ManualBroker:
    engine = TradingEngine(
        SimulatedAccountRepository(db_session),
        SimulatedPositionRepository(db_session),
        SimulatedOrderRepository(db_session),
        NavHistoryRepository(db_session),
    )
    return ManualBroker(
        session_factory=None,
        pending_repo=PendingOrderRepository(db_session),
        nav_repo=NavHistoryRepository(db_session),
        trading_engine=engine,
    )


@pytest.fixture
async def fund_with_nav(db_session: AsyncSession) -> Fund:
    from datetime import date
    f = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    n = NavHistory(fund_id=f.id, nav_date=date.today(), unit_nav=Decimal("2.0000"), accum_nav=Decimal("2.0000"))
    db_session.add(n)
    await db_session.commit()
    return f


@pytest.mark.asyncio
async def test_pending_order_repo_add_and_list(db_session: AsyncSession) -> None:
    from src.trading.models import PendingOrder
    repo = PendingOrderRepository(db_session)
    po = PendingOrder(user_id=1, fund_id=1, direction="buy", shares=Decimal("100"),
                      estimated_price=Decimal("2"), estimated_amount=Decimal("200"),
                      reason="test", priority="high")
    saved = await repo.add(po)
    assert saved.id is not None

    rows = await repo.list_by_user(1)
    assert len(rows) == 1
    assert rows[0].direction == "buy"


@pytest.mark.asyncio
async def test_pending_order_list_by_status(db_session: AsyncSession) -> None:
    from src.trading.models import PendingOrder
    repo = PendingOrderRepository(db_session)
    po = PendingOrder(user_id=1, fund_id=1, direction="sell", shares=Decimal("50"),
                      estimated_price=Decimal("3"), estimated_amount=Decimal("150"),
                      reason="test", priority="medium", status="executed")
    await repo.add(po)
    pending = await repo.list_by_user(1, status="pending")
    assert len(pending) == 0
    executed = await repo.list_by_user(1, status="executed")
    assert len(executed) == 1


@pytest.mark.asyncio
async def test_generate_instructions_empty_positions(broker: ManualBroker) -> None:
    instructions = await broker.generate_daily_instructions(1)
    assert instructions == []


@pytest.mark.asyncio
async def test_generate_instructions_with_profit(broker: ManualBroker, fund_with_nav: Fund) -> None:
    from src.trading.models import SimulatedPosition
    await broker._engine._position_repo.add(
        SimulatedPosition(user_id=1, fund_id=fund_with_nav.id, shares=Decimal("1000"),
                          avg_cost=Decimal("1.5"), total_cost=Decimal("1500"))
    )
    instructions = await broker.generate_daily_instructions(1)
    assert len(instructions) >= 1
    assert instructions[0]["direction"] == "sell"
    assert instructions[0]["priority"] == "high"


@pytest.mark.asyncio
async def test_generate_instructions_with_loss(broker: ManualBroker, fund_with_nav: Fund) -> None:
    from src.trading.models import SimulatedPosition
    await broker._engine._position_repo.add(
        SimulatedPosition(user_id=1, fund_id=fund_with_nav.id, shares=Decimal("1000"),
                          avg_cost=Decimal("3.0"), total_cost=Decimal("3000"))
    )
    instructions = await broker.generate_daily_instructions(1)
    assert len(instructions) >= 1
    assert instructions[0]["direction"] == "buy"


@pytest.mark.asyncio
async def test_save_and_get_instructions(broker: ManualBroker, fund_with_nav: Fund) -> None:
    from src.trading.models import SimulatedPosition
    await broker._engine._position_repo.add(
        SimulatedPosition(user_id=1, fund_id=fund_with_nav.id, shares=Decimal("1000"),
                          avg_cost=Decimal("1.5"), total_cost=Decimal("1500"))
    )
    saved = await broker.save_daily_instructions(1)
    assert len(saved) >= 1

    pending = await broker.get_pending_instructions(1)
    assert len(pending) >= 1
    assert pending[0]["status"] == "pending"


@pytest.mark.asyncio
async def test_mark_instruction_executed(broker: ManualBroker, fund_with_nav: Fund, db_session: AsyncSession) -> None:
    from src.trading.models import PendingOrder
    po = PendingOrder(user_id=1, fund_id=fund_with_nav.id, direction="buy", shares=Decimal("100"),
                      estimated_price=Decimal("2"), estimated_amount=Decimal("200"),
                      reason="test", priority="high")
    po = await broker._pending_repo.add(po)

    ok = await broker.mark_instruction(po.id, "executed")
    assert ok is True

    updated = await broker._pending_repo.get(po.id)
    assert updated.status == "executed"
    assert updated.executed_at is not None


@pytest.mark.asyncio
async def test_mark_instruction_not_found(broker: ManualBroker) -> None:
    ok = await broker.mark_instruction(99999, "executed")
    assert ok is False


@pytest.mark.asyncio
async def test_place_order_via_broker(broker: ManualBroker, fund_with_nav: Fund) -> None:
    result = await broker.place_order(1, fund_with_nav.id, "buy", Decimal("100"))
    assert result["success"] is True
    assert result["status"] == "filled"


@pytest.mark.asyncio
async def test_pending_order_with_notes(db_session: AsyncSession) -> None:
    from src.trading.models import PendingOrder
    repo = PendingOrderRepository(db_session)
    po = PendingOrder(user_id=1, fund_id=1, direction="buy", shares=Decimal("10"),
                      estimated_price=Decimal("5"), estimated_amount=Decimal("50"),
                      reason="manual", priority="low", notes="test note")
    saved = await repo.add(po)
    assert saved.notes == "test note"
