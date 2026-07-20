from __future__ import annotations

from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType


@pytest_asyncio.fixture
async def sample_fund(db_session: AsyncSession) -> Fund:
    fund = Fund(
        code="000001",
        name="测试基金",
        fund_type=FundType.MIXED,
        status=FundStatus.ACTIVE,
        company="测试公司",
        manager="测试经理",
        risk_level=3,
    )
    db_session.add(fund)
    await db_session.commit()
    await db_session.refresh(fund)
    return fund


@pytest.mark.asyncio
async def test_create_fund(db_session: AsyncSession) -> None:
    fund = Fund(
        code="110011",
        name="易方达中小盘混合",
        fund_type=FundType.MIXED,
        status=FundStatus.ACTIVE,
        company="易方达基金",
        risk_level=4,
    )
    db_session.add(fund)
    await db_session.commit()

    result = await db_session.execute(select(Fund).where(Fund.code == "110011"))
    saved = result.scalar_one()
    assert saved.name == "易方达中小盘混合"
    assert saved.fund_type == FundType.MIXED


@pytest.mark.asyncio
async def test_fund_repr(sample_fund: Fund) -> None:
    assert sample_fund.code == "000001"
    assert sample_fund.name == "测试基金"
    assert sample_fund.company == "测试公司"
