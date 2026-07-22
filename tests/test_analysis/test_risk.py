from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice
from src.analysis.risk import RiskAnalyzer


def _make_slice(prices: list[float], drops: list[float] | None = None, code: str = "110011") -> FundNavSlice:
    today = date.today()
    p = drops if drops else prices
    return FundNavSlice(
        nav_dates=[today - timedelta(days=len(p) - i - 1) for i in range(len(p))],
        unit_navs=[Decimal(str(v)) for v in p],
        daily_returns=[Decimal(str(p[i] - p[i - 1])) if i > 0 else Decimal("0") for i in range(len(p))],
        fund_id=1,
        fund_code=code,
    )


@pytest.fixture
def analyzer() -> RiskAnalyzer:
    return RiskAnalyzer()


@pytest.mark.asyncio
async def test_max_drawdown(analyzer: RiskAnalyzer) -> None:
    prices = [1.0, 1.1, 1.2, 1.15, 1.1, 1.05, 1.0, 0.95, 0.9, 0.85, 0.8, 0.9, 1.0]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    dd = result.get("max_drawdown")
    assert dd is not None
    assert float(dd) < 0


@pytest.mark.asyncio
async def test_sharpe(analyzer: RiskAnalyzer) -> None:
    prices = [1.0 + i * 0.005 for i in range(252)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    sharpe = result.get("sharpe")
    assert sharpe is not None


@pytest.mark.asyncio
async def test_var(analyzer: RiskAnalyzer) -> None:
    returns = [0.01 * (i % 5 - 2) for i in range(100)]
    prices = [1.0]
    for r in returns:
        prices.append(prices[-1] * (1 + r))
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("var_95") is not None
    assert result.get("var_99") is not None


@pytest.mark.asyncio
async def test_sortino(analyzer: RiskAnalyzer) -> None:
    prices = [1.0 + i * 0.003 for i in range(252)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("sortino") is not None


@pytest.mark.asyncio
async def test_calmar(analyzer: RiskAnalyzer) -> None:
    prices = [1.0 + i * 0.002 for i in range(30)]  # 30 points for vol calculation
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("calmar") is not None


@pytest.mark.asyncio
async def test_insufficient_data(analyzer: RiskAnalyzer) -> None:
    sl = _make_slice([1.0])
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("max_drawdown") is None
