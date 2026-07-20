from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice
from src.analysis.technical import TechnicalAnalyzer


def _make_slice(prices: list[float], code: str = "110011") -> FundNavSlice:
    today = date.today()
    return FundNavSlice(
        nav_dates=[today - timedelta(days=len(prices) - i - 1) for i in range(len(prices))],
        unit_navs=[Decimal(str(p)) for p in prices],
        daily_returns=[None] * len(prices),
        fund_id=1,
        fund_code=code,
    )


@pytest.fixture
def analyzer() -> TechnicalAnalyzer:
    return TechnicalAnalyzer()


@pytest.mark.asyncio
async def test_sma(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("sma_5") is not None
    assert result.get("sma_10") is not None
    assert result.get("sma_5") == Decimal("1.7")


@pytest.mark.asyncio
async def test_rsi(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0, 1.05, 1.02, 1.08, 1.03, 1.1, 1.06, 1.12, 1.07, 1.15,
              1.1, 1.18, 1.12, 1.2, 1.15, 1.22, 1.18, 1.25, 1.2, 1.28]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("rsi_14") is not None
    assert 0 < float(result.get("rsi_14", 0)) < 100  # type: ignore


@pytest.mark.asyncio
async def test_bollinger(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0 + i * 0.01 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("bb_upper") is not None
    assert result.get("bb_lower") is not None
    assert result.get("bb_middle") is not None
    assert float(result.get("bb_upper", 0)) > float(result.get("bb_lower", 0))


@pytest.mark.asyncio
async def test_macd(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0 + i * 0.005 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("macd") is not None


@pytest.mark.asyncio
async def test_volatility(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0 + (i % 5) * 0.02 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("volatility_daily") is not None


@pytest.mark.asyncio
async def test_insufficient_data(analyzer: TechnicalAnalyzer) -> None:
    prices = [1.0, 1.1]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("sma_5") is None
    assert result.get("rsi_14") is None
