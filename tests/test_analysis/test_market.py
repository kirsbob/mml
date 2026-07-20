from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice
from src.analysis.market import MarketAnalyzer


def _make_slice(prices: list[float], code: str = "000001", returns: list[Decimal | None] | None = None) -> FundNavSlice:
    today = date.today()
    r = returns if returns is not None else [None] * len(prices)
    return FundNavSlice(
        nav_dates=[today - timedelta(days=len(prices) - i - 1) for i in range(len(prices))],
        unit_navs=[Decimal(str(p)) for p in prices],
        daily_returns=r,
        fund_id=1,
        fund_code=code,
    )


@pytest.fixture
def analyzer() -> MarketAnalyzer:
    return MarketAnalyzer()


@pytest.mark.asyncio
async def test_trend_bullish(analyzer: MarketAnalyzer) -> None:
    prices = [100 + i for i in range(60)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend") == "bullish"


@pytest.mark.asyncio
async def test_trend_bearish(analyzer: MarketAnalyzer) -> None:
    prices = [160 - i for i in range(60)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend") == "bearish"


@pytest.mark.asyncio
async def test_trend_range_bound(analyzer: MarketAnalyzer) -> None:
    prices = [100 + (i % 10) for i in range(60)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend") == "range_bound"


@pytest.mark.asyncio
async def test_momentum(analyzer: MarketAnalyzer) -> None:
    prices = [100 + i * 0.5 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("momentum_1m") is not None


@pytest.mark.asyncio
async def test_ma_direction(analyzer: MarketAnalyzer) -> None:
    prices = [100 + i for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    direction = result.get("ma_direction_short")
    assert direction in ("up", "down", "flat", "unknown")


@pytest.mark.asyncio
async def test_volatility_regime(analyzer: MarketAnalyzer) -> None:
    prices = [100 + (i % 3) * 2 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    regime = result.get("volatility_regime")
    assert regime in ("low", "normal", "high", "extreme", "unknown")


@pytest.mark.asyncio
async def test_insufficient_data(analyzer: MarketAnalyzer) -> None:
    sl = _make_slice([100] * 10)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend") == "unknown"


@pytest.mark.asyncio
async def test_trend_unknown_30_days(analyzer: MarketAnalyzer) -> None:
    prices = [100 + i * 0.5 for i in range(30)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend") == "unknown"


@pytest.mark.asyncio
async def test_trend_strength_low_data(analyzer: MarketAnalyzer) -> None:
    prices = [100 + i for i in range(25)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("trend_strength") is not None


@pytest.mark.asyncio
async def test_volatility_regime_edge(analyzer: MarketAnalyzer) -> None:
    n = 60
    rets = [None] + [Decimal(str(0.001 * (i % 3 - 1))) for i in range(n)]
    prices = [100.0]
    for r in rets[1:]:
        prices.append(round(prices[-1] * (1 + float(r)), 4))
    assert len(prices) == len(rets)
    sl = _make_slice(prices, returns=rets)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("volatility_regime") in ("low", "normal", "high", "extreme", "unknown")
