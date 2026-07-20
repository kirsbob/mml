from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, FundNavSlice
from src.analysis.fundamental import FundamentalAnalyzer
from src.analysis.manager import ManagerChangeAnalyzer
from src.analysis.market import MarketAnalyzer
from src.analysis.performance import PerformanceAnalyzer
from src.analysis.risk import RiskAnalyzer
from src.analysis.risk_engine import RiskEngine
from src.analysis.sector import SectorAnalyzer
from src.analysis.technical import TechnicalAnalyzer
from src.models.analysis import FundAnalysis
from src.models.fund import Fund
from src.repository.analysis_repository import FundAnalysisRepository
from src.repository.nav_repository import NavHistoryRepository

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    fund_id: int
    fund_code: str
    period: str
    created: bool = False
    metrics_count: int = 0
    errors: list[str] = field(default_factory=list)
    alerts: int = 0
    max_risk_severity: str = "ok"


class AnalysisEngine:
    def __init__(
        self,
        nav_repo: NavHistoryRepository,
        analysis_repo: FundAnalysisRepository,
        analyzers: list[Analyzer] | None = None,
        risk_engine: RiskEngine | None = None,
    ) -> None:
        self._nav_repo = nav_repo
        self._analysis_repo = analysis_repo
        self._risk_engine = risk_engine
        self._analyzers = analyzers or [
            TechnicalAnalyzer(),
            RiskAnalyzer(),
            PerformanceAnalyzer(),
            FundamentalAnalyzer(),
            MarketAnalyzer(),
            SectorAnalyzer(),
            ManagerChangeAnalyzer(),
        ]

    async def analyze_fund(
        self,
        fund: Fund,
        period: AnalysisPeriod = AnalysisPeriod.YEAR,
    ) -> AnalysisResult:
        result = AnalysisResult(fund_id=fund.id, fund_code=fund.code, period=period.value)
        try:
            nav_slice = await self._load_nav_data(fund, period)
            if nav_slice.size < 2:
                result.errors.append(f"Insufficient NAV data ({nav_slice.size} records)")
                return result

            merged: dict[str, Any] = {}
            for analyzer in self._analyzers:
                try:
                    ar = await analyzer.analyze(nav_slice, period)
                    merged.update(ar.metrics)
                except Exception as e:
                    result.errors.append(f"{analyzer.name}: {e}")

            await self._store_analysis(fund.id, period, merged)
            result.created = True
            result.metrics_count = len(merged)

            if self._risk_engine:
                risk_result = await self._risk_engine.evaluate_fund(fund, None, nav_slice=nav_slice, metrics=merged)
                result.alerts = risk_result.alert_count
                result.max_risk_severity = risk_result.max_severity
                result.errors.extend(
                    f"Risk: {e.message}" for e in risk_result.triggered
                    if e.severity == "error" or e.severity == "critical"
                )
        except Exception as e:
            result.errors.append(str(e))
        return result

    async def analyze_all_funds(
        self,
        funds: list[Fund],
        period: AnalysisPeriod = AnalysisPeriod.YEAR,
    ) -> list[AnalysisResult]:
        results: list[AnalysisResult] = []
        for fund in funds:
            ar = await self.analyze_fund(fund, period)
            results.append(ar)
            if ar.errors:
                logger.warning("Analysis %s: %s", fund.code, "; ".join(ar.errors))
        return results

    async def _load_nav_data(self, fund: Fund, period: AnalysisPeriod) -> FundNavSlice:
        if period == AnalysisPeriod.MAX:
            navs = await self._nav_repo.list_by_fund(fund.id, limit=5000)
        else:
            end = date.today()
            start = end - timedelta(days=period.days())
            navs = await self._nav_repo.list_by_date_range(fund.id, start, end)
        if not navs:
            return FundNavSlice(nav_dates=[], unit_navs=[], daily_returns=[], fund_id=fund.id, fund_code=fund.code, fund_name=fund.name)
        navs_sorted = sorted(navs, key=lambda n: n.nav_date)
        return FundNavSlice(
            nav_dates=[n.nav_date for n in navs_sorted],
            unit_navs=[n.unit_nav for n in navs_sorted],
            daily_returns=[n.daily_return for n in navs_sorted],
            fund_id=fund.id,
            fund_code=fund.code,
            fund_name=fund.name or "",
        )

    async def _store_analysis(self, fund_id: int, period: AnalysisPeriod, metrics: dict[str, Any]) -> None:
        def d(key: str) -> Decimal | None:
            v = metrics.get(key)
            if v is None:
                return None
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except (ValueError, TypeError):
                return None

        analysis = FundAnalysis(
            fund_id=fund_id,
            analysis_type="deterministic",
            period=period.value,
            return_rate=d("return_rate"),
            annual_return=d("annual_return"),
            max_drawdown=d("max_drawdown"),
            volatility=d("volatility_annual"),
            sharpe=d("sharpe"),
            win_rate=d("win_rate"),
            avg_win=d("avg_win"),
            avg_loss=d("avg_loss"),
            analysis_text=str(metrics),
        )
        await self._analysis_repo.add(analysis)
