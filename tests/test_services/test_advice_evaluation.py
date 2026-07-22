from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.advice import RebalanceAdvice
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.repository.advice_repository import RebalanceAdviceRepository
from src.repository.nav_repository import NavHistoryRepository
from src.services.advice_evaluation import evaluate_advice, run_advice_evaluation


@pytest.mark.asyncio
async def test_evaluate_buy_executed_up(db_session: AsyncSession) -> None:
    """buy + executed + 上涨 → correct"""
    verdict = evaluate_advice("buy", Decimal("10"), Decimal("11"), was_executed=True)
    assert verdict == "correct"


@pytest.mark.asyncio
async def test_evaluate_buy_executed_down(db_session: AsyncSession) -> None:
    """buy + executed + 下跌 → incorrect"""
    verdict = evaluate_advice("buy", Decimal("10"), Decimal("9"), was_executed=True)
    assert verdict == "incorrect"


@pytest.mark.asyncio
async def test_evaluate_buy_skipped_up(db_session: AsyncSession) -> None:
    """buy + skipped + 上涨 → incorrect（踏空）"""
    verdict = evaluate_advice("buy", Decimal("10"), Decimal("11"), was_executed=False)
    assert verdict == "incorrect"


@pytest.mark.asyncio
async def test_evaluate_buy_skipped_down(db_session: AsyncSession) -> None:
    """buy + skipped + 下跌 → correct（躲跌）"""
    verdict = evaluate_advice("buy", Decimal("10"), Decimal("9"), was_executed=False)
    assert verdict == "correct"


@pytest.mark.asyncio
async def test_evaluate_sell_executed_down(db_session: AsyncSession) -> None:
    """sell + executed + 下跌 → correct（止盈/止损成功）"""
    verdict = evaluate_advice("sell", Decimal("10"), Decimal("9"), was_executed=True)
    assert verdict == "correct"


@pytest.mark.asyncio
async def test_evaluate_sell_executed_up(db_session: AsyncSession) -> None:
    """sell + executed + 上涨 → incorrect（卖飞）"""
    verdict = evaluate_advice("sell", Decimal("10"), Decimal("11"), was_executed=True)
    assert verdict == "incorrect"


@pytest.mark.asyncio
async def test_evaluate_sell_skipped_down(db_session: AsyncSession) -> None:
    """sell + skipped + 下跌 → incorrect（应卖未卖）"""
    verdict = evaluate_advice("sell", Decimal("10"), Decimal("9"), was_executed=False)
    assert verdict == "incorrect"


@pytest.mark.asyncio
async def test_evaluate_sell_skipped_up(db_session: AsyncSession) -> None:
    """sell + skipped + 上涨 → correct（捂住对了）"""
    verdict = evaluate_advice("sell", Decimal("10"), Decimal("11"), was_executed=False)
    assert verdict == "correct"


@pytest.mark.asyncio
async def test_evaluate_hold_always_neutral(db_session: AsyncSession) -> None:
    """hold → 始终 neutral"""
    assert evaluate_advice("hold", Decimal("10"), Decimal("11"), True) == "neutral"
    assert evaluate_advice("hold", Decimal("10"), Decimal("9"), False) == "neutral"


@pytest.mark.asyncio
async def test_evaluate_noise_threshold(db_session: AsyncSession) -> None:
    """涨跌幅<1% → neutral"""
    verdict = evaluate_advice("buy", Decimal("100"), Decimal("100.5"), was_executed=True)
    assert verdict == "neutral"


@pytest.mark.asyncio
async def test_evaluate_add_reduce_aliases(db_session: AsyncSession) -> None:
    """add 等价 buy, reduce 等价 sell"""
    assert evaluate_advice("add", Decimal("10"), Decimal("11"), True) == "correct"
    assert evaluate_advice("reduce", Decimal("10"), Decimal("9"), True) == "correct"


@pytest.mark.asyncio
async def test_run_advice_evaluation(
    db_session: AsyncSession,
) -> None:
    """完整回填任务流程：创建7天前建议→快进→评估→校验verdict"""
    from datetime import date

    fund = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(fund)
    await db_session.commit()
    await db_session.refresh(fund)

    old_date = datetime.now() - timedelta(days=8)

    nav = NavHistory(fund_id=fund.id, nav_date=date.today(), unit_nav=Decimal("8.0000"))
    db_session.add(nav)
    await db_session.commit()

    advice = RebalanceAdvice(
        portfolio_id=1,
        advice_type="rebalance",
        reason="测试建议",
        confidence=Decimal("0.8"),
        direction="buy",
        fund_code=fund.code,
        fund_name=fund.name,
        target_pct=Decimal("20"),
        current_pct=Decimal("15"),
        nav_at_generation=Decimal("10.0000"),
        status="executed",
        created_at=old_date,
    )
    db_session.add(advice)
    await db_session.commit()

    advice_repo = RebalanceAdviceRepository(db_session)
    nav_repo = NavHistoryRepository(db_session)

    result = await run_advice_evaluation(advice_repo, nav_repo)
    assert result["evaluated"] >= 1

    updated = await advice_repo.get(advice.id)
    assert updated.outcome_evaluated is True
    assert updated.outcome_verdict in ("correct", "incorrect", "neutral")
    assert updated.nav_current is not None
