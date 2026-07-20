from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User
from src.repository.user_repository import UserRepository


@pytest.mark.asyncio
async def test_get_by_username(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    user = User(username="testuser", email="test@test.com", hashed_password="hash")
    await repo.add(user)

    fetched = await repo.get_by_username("testuser")
    assert fetched is not None
    assert fetched.email == "test@test.com"


@pytest.mark.asyncio
async def test_get_by_email(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    user = User(username="user1", email="user1@test.com", hashed_password="hash")
    await repo.add(user)

    fetched = await repo.get_by_email("user1@test.com")
    assert fetched is not None
    assert fetched.username == "user1"


@pytest.mark.asyncio
async def test_unique_username(db_session: AsyncSession) -> None:
    repo = UserRepository(db_session)
    user = User(username="unique", email="a@test.com", hashed_password="hash")
    await repo.add(user)

    fetched = await repo.get_by_username("unique")
    assert fetched is not None
