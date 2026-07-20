from __future__ import annotations

from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal


class MarketAnalyzer(Analyzer):
    name = "market"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        prices = nav_slice.as_prices()
        returns = nav_slice.as_returns()
        metrics: dict[str, Any] = {}

        if len(prices) < 20:
            return AnalyzerResult(
                fund_id=nav_slice.fund_id,
                fund_code=nav_slice.fund_code,
                period=period,
                metrics={"trend": "unknown"},
            )

        metrics["trend"] = self._determine_trend(prices)
        metrics["trend_strength"] = _decimal(self._trend_strength(prices))
        metrics["momentum_1m"] = _decimal(self._momentum(prices, 20))
        metrics["momentum_3m"] = _decimal(self._momentum(prices, 60)) if len(prices) >= 60 else None
        metrics["ma_direction_short"] = self._ma_direction(prices, 5, 10)
        metrics["ma_direction_long"] = self._ma_direction(prices, 20, 60)

        sma_20 = sum(prices[-20:]) / 20 if len(prices) >= 20 else prices[-1]
        sma_60 = sum(prices[-60:]) / 60 if len(prices) >= 60 else sma_20
        metrics["price_vs_sma_20"] = _decimal((prices[-1] - sma_20) / sma_20)
        metrics["price_vs_sma_60"] = _decimal((prices[-1] - sma_60) / sma_60)

        if returns:
            recent = returns[-20:] if len(returns) >= 20 else returns
            metrics["volatility_regime"] = self._volatility_regime(recent)

        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    def _determine_trend(self, prices: list[float]) -> str:
        n = len(prices)
        if n < 40:
            return "unknown"
        half = n // 2
        first_half = prices[:half]
        second_half = prices[half:]
        first_avg = sum(first_half) / len(first_half)
        second_avg = sum(second_half) / len(second_half)
        change = (second_avg - first_avg) / first_avg if first_avg != 0 else 0

        recent_20 = prices[-20:]
        sma_20 = sum(recent_20) / 20
        sma_60 = sum(prices[-60:]) / 60 if n >= 60 else sma_20

        if change > 0.05 and sma_20 > sma_60:
            return "bullish"
        elif change < -0.05 and sma_20 < sma_60:
            return "bearish"
        else:
            return "range_bound"

    def _trend_strength(self, prices: list[float]) -> float:
        n = len(prices)
        if n < 20:
            return 0.0
        from src.analysis.technical import TechnicalAnalyzer
        tech = TechnicalAnalyzer()
        rsi = tech._rsi(prices, 14)
        return abs(rsi - 50) / 50

    def _momentum(self, prices: list[float], window: int) -> float:
        if len(prices) < window + 1:
            return 0.0
        return (prices[-1] - prices[-window - 1]) / prices[-window - 1]

    def _ma_direction(self, prices: list[float], fast: int, slow: int) -> str:
        if len(prices) < slow + fast:
            return "unknown"
        ma_fast = sum(prices[-fast:]) / fast
        ma_slow = sum(prices[-slow:]) / slow
        if ma_fast > ma_slow * 1.01:
            return "up"
        elif ma_fast < ma_slow * 0.99:
            return "down"
        return "flat"

    def _volatility_regime(self, returns: list[float]) -> str:
        if len(returns) < 10:
            return "unknown"
        import math
        mean = sum(returns) / len(returns)
        variance = sum((r - mean) ** 2 for r in returns) / len(returns)
        vol = math.sqrt(variance)
        ann_vol = vol * math.sqrt(252)
        if ann_vol < 0.10:
            return "low"
        elif ann_vol < 0.20:
            return "normal"
        elif ann_vol < 0.35:
            return "high"
        return "extreme"
