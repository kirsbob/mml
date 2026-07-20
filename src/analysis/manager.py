from __future__ import annotations

from decimal import Decimal
from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal


class ManagerChangeAnalyzer(Analyzer):
    """Detects fund manager changes (requires manager data source, currently placeholder)."""

    name = "manager"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        metrics: dict[str, Any] = {
            "manager_changed": False,
            "current_manager": "未知",
            "manager_since": None,
            "previous_manager": None,
            "note": "基金经理数据未接入，暂无法检测变更",
        }
        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )
