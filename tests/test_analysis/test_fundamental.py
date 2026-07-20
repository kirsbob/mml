from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice
from src.analysis.fundamental import FundamentalAnalyzer


def _make_slice(prices: list[float], code: str = "110011", returns: list[Decimal | None] | None = None) -> FundNavSlice:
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
def analyzer() -> FundamentalAnalyzer:
    return FundamentalAnalyzer()


@pytest.mark.asyncio
async def test_score_range(analyzer: FundamentalAnalyzer) -> None:
    prices = [1.0 + i * 0.005 for i in range(100)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    score = result.get("score")
    assert score is not None
    assert 0 <= float(score) <= 100


@pytest.mark.asyncio
async def test_high_score_for_rising_fund(analyzer: FundamentalAnalyzer) -> None:
    prices = [1.0 + i * 0.01 for i in range(200)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert float(result.get("score", 0)) > 50


@pytest.mark.asyncio
async def test_low_score_for_falling_fund(analyzer: FundamentalAnalyzer) -> None:
    prices = [2.0 - i * 0.01 for i in range(100)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert float(result.get("score", 100)) < 80


@pytest.mark.asyncio
async def test_risk_level_mapping(analyzer: FundamentalAnalyzer) -> None:
    prices = [1.0 + i * 0.02 for i in range(100)]
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    rl = result.get("risk_level")
    assert rl is not None
    assert 1 <= int(rl) <= 5


@pytest.mark.asyncio
async def test_grade_mapping(analyzer: FundamentalAnalyzer) -> None:
    prices = [1.0] * 50
    sl = _make_slice(prices)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    grade = result.get("grade")
    assert grade in ("A", "B", "C", "D", "E")


@pytest.mark.asyncio
async def test_insufficient_data(analyzer: FundamentalAnalyzer) -> None:
    sl = _make_slice([1.0])
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("score") == 50.0


@pytest.mark.asyncio
async def test_stability_low_data(analyzer: FundamentalAnalyzer) -> None:
    sl = _make_slice([1.0, 1.1, 1.2, 1.3, 1.4])
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("stability_score") is not None


@pytest.mark.asyncio
async def test_return_score_low_start(analyzer: FundamentalAnalyzer) -> None:
    sl = _make_slice([0.001, 1.0])
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("return_score") is not None


@pytest.mark.asyncio
async def test_consistency_low_data(analyzer: FundamentalAnalyzer) -> None:
    rets = [None, Decimal("0.01"), Decimal("-0.01"), Decimal("0.02")]
    sl = _make_slice([1.0, 1.01, 1.0, 1.02], returns=rets)
    result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
    assert result.get("consistency_score") is not None


@pytest.mark.asyncio
async def test_max_drawdown_brackets(analyzer: FundamentalAnalyzer) -> None:
    for p in [[1.0, 1.02, 1.01], [1.0, 1.12, 1.05], [1.0, 1.25, 0.9], [1.0, 1.45, 0.75], [1.0, 2.0, 0.5]]:
        sl = _make_slice(p)
        result = await analyzer.analyze(sl, AnalysisPeriod.YEAR)
        assert result.get("score") is not None
