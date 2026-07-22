from __future__ import annotations

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import and_, select, update

from src.models.advice import AIAdvice, RebalanceAdvice
from src.repository.base import Repository


class AIAdviceRepository(Repository[AIAdvice]):
    def _model(self) -> type[AIAdvice]:
        return AIAdvice

    async def list_by_fund(self, fund_id: int) -> list[AIAdvice]:
        return await self.list(fund_id=fund_id)

    async def get_latest_by_fund(self, fund_id: int) -> AIAdvice | None:
        result = await self._session.execute(
            select(AIAdvice)
            .where(AIAdvice.fund_id == fund_id)
            .order_by(AIAdvice.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_by_type(self, advice_type: str) -> list[AIAdvice]:
        return await self.list(advice_type=advice_type)


class RebalanceAdviceRepository(Repository[RebalanceAdvice]):
    def _model(self) -> type[RebalanceAdvice]:
        return RebalanceAdvice

    async def list_by_portfolio(self, portfolio_id: int) -> list[RebalanceAdvice]:
        return await self.list(portfolio_id=portfolio_id)

    async def get_latest_by_portfolio(self, portfolio_id: int) -> RebalanceAdvice | None:
        result = await self._session.execute(
            select(RebalanceAdvice)
            .where(RebalanceAdvice.portfolio_id == portfolio_id)
            .order_by(RebalanceAdvice.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_unevaluated(self, days: int = 7) -> list[RebalanceAdvice]:
        cutoff = datetime.now() - timedelta(days=days)
        result = await self._session.execute(
            select(RebalanceAdvice)
            .where(
                and_(
                    RebalanceAdvice.outcome_evaluated == False,
                    RebalanceAdvice.created_at < cutoff,
                    RebalanceAdvice.direction.isnot(None),
                    RebalanceAdvice.nav_at_generation.isnot(None),
                )
            )
            .order_by(RebalanceAdvice.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_by_direction(self, direction: str) -> list[RebalanceAdvice]:
        return await self.list(direction=direction)

    async def bulk_update_outcomes(self, updates: list[dict]) -> int:
        count = 0
        for item in updates:
            stmt = (
                update(RebalanceAdvice)
                .where(RebalanceAdvice.id == item["id"])
                .values(
                    outcome_evaluated=item.get("outcome_evaluated", True),
                    outcome_verdict=item.get("outcome_verdict", "pending"),
                    nav_current=item.get("nav_current"),
                )
            )
            await self._session.execute(stmt)
            count += 1
        await self._session.commit()
        return count
