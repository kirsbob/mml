from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.fund import Fund, FundStatus, FundType
from src.repository.fund_repository import FundRepository


@pytest.mark.asyncio
async def test_add_and_get(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    created = await repo.add(fund)
    assert created.id > 0
    assert created.code == "110011"

    fetched = await repo.get(created.id)
    assert fetched is not None
    assert fetched.name == "Test Fund"


@pytest.mark.asyncio
async def test_list_all(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund1 = Fund(code="110011", name="Fund A", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    fund2 = Fund(code="110022", name="Fund B", fund_type=FundType.BOND, status=FundStatus.ACTIVE)
    await repo.add_all([fund1, fund2])

    all_funds = await repo.list_all()
    assert len(all_funds) == 2


@pytest.mark.asyncio
async def test_list_with_filters(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund1 = Fund(code="110011", name="Fund A", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    fund2 = Fund(code="110022", name="Fund B", fund_type=FundType.BOND, status=FundStatus.ACTIVE)
    await repo.add_all([fund1, fund2])

    mixed = await repo.list(fund_type=FundType.MIXED)
    assert len(mixed) == 1
    assert mixed[0].code == "110011"

    bond = await repo.list(fund_type=FundType.BOND)
    assert len(bond) == 1


@pytest.mark.asyncio
async def test_update(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="Original", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    created = await repo.add(fund)

    created.name = "Updated Name"
    updated = await repo.update(created)
    assert updated.name == "Updated Name"


@pytest.mark.asyncio
async def test_update_fields(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="Original", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    created = await repo.add(fund)

    updated = await repo.update_fields(created.id, name="Updated", risk_level=4)
    assert updated is not None
    assert updated.name == "Updated"
    assert updated.risk_level == 4


@pytest.mark.asyncio
async def test_delete(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="To Delete", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    created = await repo.add(fund)

    deleted = await repo.delete(created.id)
    assert deleted is True

    fetched = await repo.get(created.id)
    assert fetched is None


@pytest.mark.asyncio
async def test_delete_nonexistent(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    result = await repo.delete(99999)
    assert result is False


@pytest.mark.asyncio
async def test_count(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund1 = Fund(code="110011", name="A", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    fund2 = Fund(code="110022", name="B", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    await repo.add_all([fund1, fund2])

    count = await repo.count()
    assert count == 2

    count_mixed = await repo.count(fund_type=FundType.MIXED)
    assert count_mixed == 2


@pytest.mark.asyncio
async def test_exists(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="Exists Test", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    created = await repo.add(fund)

    assert await repo.exists(created.id) is True
    assert await repo.exists(99999) is False


@pytest.mark.asyncio
async def test_get_by_code(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="By Code", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    await repo.add(fund)

    fetched = await repo.get_by_code("110011")
    assert fetched is not None
    assert fetched.name == "By Code"

    not_found = await repo.get_by_code("999999")
    assert not_found is None


@pytest.mark.asyncio
async def test_search(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    fund = Fund(code="110011", name="易方达中小盘混合", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    await repo.add(fund)

    results = await repo.search("易方达")
    assert len(results) >= 1

    results_by_code = await repo.search("110011")
    assert len(results_by_code) >= 1


@pytest.mark.asyncio
async def test_paginate(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    funds = [
        Fund(code=f"110{i:03d}", name=f"Fund {i}", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
        for i in range(10)
    ]
    await repo.add_all(funds)

    page1, total = await repo.paginate(offset=0, limit=3)
    assert len(page1) == 3
    assert total == 10

    page2, total = await repo.paginate(offset=3, limit=3)
    assert len(page2) == 3
    assert total == 10

    page4, total = await repo.paginate(offset=9, limit=3)
    assert len(page4) == 1
    assert total == 10


@pytest.mark.asyncio
async def test_paginate_with_filters(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    funds = [
        Fund(code=f"110{i:03d}", name=f"Fund {i}", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
        for i in range(5)
    ]
    inactive = Fund(code="220011", name="Inactive", fund_type=FundType.MIXED, status=FundStatus.CLOSED)
    await repo.add_all([*funds, inactive])

    items, total = await repo.paginate(offset=0, limit=10, status=FundStatus.ACTIVE)
    assert len(items) == 5
    assert total == 5


@pytest.mark.asyncio
async def test_list_ordered(db_session: AsyncSession) -> None:
    repo = FundRepository(db_session)
    funds = [
        Fund(code=f"110{i:03d}", name=f"Fund {chr(65+i)}", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
        for i in range(3)
    ]
    await repo.add_all(funds)

    asc_list = await repo.list(order_by="code", desc=False)
    assert len(asc_list) == 3
    assert asc_list[0].code == "110000"

    desc_list = await repo.list(order_by="code", desc=True)
    assert len(desc_list) == 3
    assert desc_list[0].code == "110002"
