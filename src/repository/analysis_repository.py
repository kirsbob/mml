from __future__ import annotations

from sqlalchemy import select

from src.models.analysis import FundAnalysis, MacroAnalysis, MarketAnalysis
from src.repository.base import Repository


class FundAnalysisRepository(Repository[FundAnalysis]):
    def _model(self) -> type[FundAnalysis]:
        return FundAnalysis

    async def list_by_fund(self, fund_id: int) -> list[FundAnalysis]:
        return await self.list(fund_id=fund_id)

    async def get_latest_by_fund(self, fund_id: int) -> FundAnalysis | None:
        result = await self._session.execute(
            select(FundAnalysis)
            .where(FundAnalysis.fund_id == fund_id)
            .order_by(FundAnalysis.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


class MarketAnalysisRepository(Repository[MarketAnalysis]):
    def _model(self) -> type[MarketAnalysis]:
        return MarketAnalysis

    async def list_by_type(self, analysis_type: str) -> list[MarketAnalysis]:
        result = await self._session.execute(
            select(MarketAnalysis)
            .where(MarketAnalysis.analysis_type == analysis_type)
            .order_by(MarketAnalysis.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest(self, analysis_type: str) -> MarketAnalysis | None:
        result = await self._session.execute(
            select(MarketAnalysis)
            .where(MarketAnalysis.analysis_type == analysis_type)
            .order_by(MarketAnalysis.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


class MacroAnalysisRepository(Repository[MacroAnalysis]):
    def _model(self) -> type[MacroAnalysis]:
        return MacroAnalysis

    async def list_by_type(self, analysis_type: str) -> list[MacroAnalysis]:
        result = await self._session.execute(
            select(MacroAnalysis)
            .where(MacroAnalysis.analysis_type == analysis_type)
            .order_by(MacroAnalysis.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest(self, analysis_type: str) -> MacroAnalysis | None:
        result = await self._session.execute(
            select(MacroAnalysis)
            .where(MacroAnalysis.analysis_type == analysis_type)
            .order_by(MacroAnalysis.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
