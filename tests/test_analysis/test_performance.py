from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice
from src.analysis.performance import PerformanceAnalyzer


def _make_slice(prices: list[float], code: str = "110011") -> FundNavSlice:
    today = date.today()
    returns = [Decimal(str(prices[i] - prices[i - 1])) if i > 0 else Decimal("0") for i in range(len(prices))]
    return FundNavSlice(
        nav_dates=[today - timedelta(days=len(prices) - i - 1) for i in range(len(prices))],
        unit_navs=[Decimal(str(p)) for p in prices],
        daily_returns=returns,
        fund_id=1,
        fund_code=code,
    )


@pytest.fixture
def analyzer() -> PerformanceAnalyzer:
    return PerformanceAnalyzer()


@pytest.mark.asyncio
async def test_return_rate(analyzer: PerformanceAnalyzer) -> None:
    prices = [1.0, 1.1, 1.2, 1.15, 1.25]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    rr = result.get("return_rate")
    assert rr is not None
    assert float(rr) > 0


@pytest.mark.asyncio
async def test_annual_return(analyzer: PerformanceAnalyzer) -> None:
    prices = [1.0 + i * 0.001 for i in range(252)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    ar = result.get("annual_return")
    assert ar is not None


@pytest.mark.asyncio
async def test_win_rate(analyzer: PerformanceAnalyzer) -> None:
    prices = [1.0, 1.01, 1.02, 1.015, 1.03, 1.025, 1.04, 1.035, 1.05]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    wr = result.get("win_rate")
    assert wr is not None
    assert float(wr) > 0


@pytest.mark.asyncio
async def test_profit_factor(analyzer: PerformanceAnalyzer) -> None:
    prices = [1.0, 1.05, 0.98, 1.03, 0.97, 1.04, 0.96, 1.02]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    pf = result.get("profit_factor")
    assert pf is not None


@pytest.mark.asyncio
async def test_best_worst_day(analyzer: PerformanceAnalyzer) -> None:
    prices = [1.0, 1.1, 0.9, 1.05]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("best_day") is not None
    assert result.get("worst_day") is not None
    assert float(result.get("best_day", 0)) >= float(result.get("worst_day", 0))


@pytest.mark.asyncio
async def test_insufficient_data(analyzer: PerformanceAnalyzer) -> None:
    sl = _make_slice([1.0])
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("return_rate") == Decimal("0")
