from __future__ import annotations

from sqlalchemy import and_, select

from src.repository.base import Repository
from src.trading.models import SimulatedAccount, SimulatedOrder, SimulatedPosition


class SimulatedAccountRepository(Repository[SimulatedAccount]):
    def _model(self) -> type[SimulatedAccount]:
        return SimulatedAccount

    async def get_by_user(self, user_id: int) -> SimulatedAccount | None:
        result = await self._session.execute(
            select(SimulatedAccount).where(SimulatedAccount.user_id == user_id)
        )
        return result.scalar_one_or_none()


class SimulatedPositionRepository(Repository[SimulatedPosition]):
    def _model(self) -> type[SimulatedPosition]:
        return SimulatedPosition

    async def get_by_user_and_fund(self, user_id: int, fund_id: int) -> SimulatedPosition | None:
        result = await self._session.execute(
            select(SimulatedPosition).where(
                and_(SimulatedPosition.user_id == user_id, SimulatedPosition.fund_id == fund_id)
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: int) -> list[SimulatedPosition]:
        result = await self._session.execute(
            select(SimulatedPosition).where(SimulatedPosition.user_id == user_id)
        )
        return list(result.scalars().all())


class SimulatedOrderRepository(Repository[SimulatedOrder]):
    def _model(self) -> type[SimulatedOrder]:
        return SimulatedOrder

    async def list_by_user(self, user_id: int, limit: int = 50) -> list[SimulatedOrder]:
        result = await self._session.execute(
            select(SimulatedOrder)
            .where(SimulatedOrder.user_id == user_id)
            .order_by(SimulatedOrder.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_user_and_fund(self, user_id: int, fund_id: int, limit: int = 20) -> list[SimulatedOrder]:
        result = await self._session.execute(
            select(SimulatedOrder)
            .where(and_(SimulatedOrder.user_id == user_id, SimulatedOrder.fund_id == fund_id))
            .order_by(SimulatedOrder.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_pending(self) -> list[SimulatedOrder]:
        result = await self._session.execute(
            select(SimulatedOrder)
            .where(SimulatedOrder.status == "pending")
            .order_by(SimulatedOrder.created_at.asc())
        )
        return list(result.scalars().all())
