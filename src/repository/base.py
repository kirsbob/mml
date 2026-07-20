from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from sqlalchemy import delete as sa_delete, select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.expression import asc as asc_, desc as desc_

from src.models.base import Base

T = TypeVar("T", bound=Base)


class Repository(ABC, Generic[T]):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @abstractmethod
    def _model(self) -> type[T]: ...

    async def get(self, id: int) -> T | None:
        return await self._session.get(self._model(), id)

    async def list(
        self, *, order_by: str | None = None, desc: bool = False, **filters: Any
    ) -> list[T]:
        stmt = select(self._model())
        for key, value in filters.items():
            column = getattr(self._model(), key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        if order_by:
            col = getattr(self._model(), order_by, None)
            if col is not None:
                stmt = stmt.order_by(desc_(col) if desc else asc_(col))
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_all(self) -> list[T]:
        result = await self._session.execute(select(self._model()))
        return list(result.scalars().all())

    async def add(self, entity: T) -> T:
        self._session.add(entity)
        await self._session.commit()
        await self._session.refresh(entity)
        return entity

    async def add_all(self, entities: list[T]) -> list[T]:
        self._session.add_all(entities)
        await self._session.commit()
        for e in entities:
            await self._session.refresh(e)
        return entities

    async def update(self, entity: T) -> T:
        merged = await self._session.merge(entity)
        await self._session.commit()
        return merged

    async def update_fields(self, id: int, **values: Any) -> T | None:
        stmt = sa_update(self._model()).where(self._model().id == id).values(**values)
        await self._session.execute(stmt)
        await self._session.commit()
        return await self.get(id)

    async def paginate(
        self,
        *,
        offset: int = 0,
        limit: int = 20,
        order_by: str | None = None,
        desc: bool = False,
        **filters: Any,
    ) -> tuple[list[T], int]:
        total = await self.count(**filters)
        stmt = select(self._model())
        for key, value in filters.items():
            column = getattr(self._model(), key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        if order_by:
            col = getattr(self._model(), order_by, None)
            if col is not None:
                stmt = stmt.order_by(desc_(col) if desc else asc_(col))
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        items = list(result.scalars().all())
        return items, total

    async def delete(self, id: int) -> bool:
        obj = await self.get(id)
        if obj is None:
            return False
        await self._session.delete(obj)
        await self._session.commit()
        return True

    async def delete_many(self, **filters: Any) -> int:
        stmt = sa_delete(self._model())
        for key, value in filters.items():
            column = getattr(self._model(), key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount

    async def count(self, **filters: Any) -> int:
        stmt = select(self._model())
        for key, value in filters.items():
            column = getattr(self._model(), key, None)
            if column is not None:
                stmt = stmt.where(column == value)
        result = await self._session.execute(stmt)
        return len(result.scalars().all())

    async def exists(self, id: int) -> bool:
        return await self.get(id) is not None
