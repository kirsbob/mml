from __future__ import annotations

import math
from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal


class TechnicalAnalyzer(Analyzer):
    name = "technical"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        prices = nav_slice.as_prices()
        returns = nav_slice.as_returns()
        metrics: dict[str, Any] = {}

        if len(prices) >= 5:
            metrics["sma_5"] = _decimal(self._sma(prices, 5))
            metrics["sma_10"] = _decimal(self._sma(prices, 10)) if len(prices) >= 10 else None
            metrics["sma_20"] = _decimal(self._sma(prices, 20)) if len(prices) >= 20 else None
            metrics["sma_60"] = _decimal(self._sma(prices, 60)) if len(prices) >= 60 else None
            metrics["ema_12"] = _decimal(self._ema(prices, 12))
            metrics["ema_26"] = _decimal(self._ema(prices, 26)) if len(prices) >= 26 else None

            macro, signal, hist = self._macd(prices)
            metrics["macd"] = _decimal(macro)
            metrics["macd_signal"] = _decimal(signal)
            metrics["macd_histogram"] = _decimal(hist)

        if len(prices) >= 20:
            bb_mid, bb_upper, bb_lower = self._bollinger(prices, 20)
            metrics["bb_middle"] = _decimal(bb_mid)
            metrics["bb_upper"] = _decimal(bb_upper)
            metrics["bb_lower"] = _decimal(bb_lower)
            metrics["bb_width"] = _decimal(bb_upper - bb_lower)
            if bb_mid and bb_mid != 0:
                metrics["bb_position"] = _decimal((prices[-1] - bb_lower) / (bb_upper - bb_lower))

        if len(prices) >= 14:
            metrics["rsi_14"] = _decimal(self._rsi(prices, 14))

        if returns:
            metrics["volatility_daily"] = _decimal(self._volatility(returns))
            metrics["volatility_annual"] = _decimal(self._volatility(returns) * math.sqrt(252))

        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    def _sma(self, prices: list[float], window: int) -> float:
        if len(prices) < window:
            return 0.0
        return sum(prices[-window:]) / window

    def _ema(self, prices: list[float], window: int) -> float:
        if len(prices) < window:
            return float(prices[-1]) if prices else 0.0
        k = 2.0 / (window + 1)
        ema = sum(prices[:window]) / window
        for p in prices[window:]:
            ema = p * k + ema * (1 - k)
        return ema

    def _macd(self, prices: list[float]) -> tuple[float, float, float]:
        if len(prices) < 26:
            return 0.0, 0.0, 0.0
        ema12 = self._ema(prices, 12)
        ema26 = self._ema(prices, 26)
        macd_line = ema12 - ema26
        signal = self._ema(list(range(len(prices))) + [macd_line], 9)
        return macd_line, signal, macd_line - signal

    def _bollinger(self, prices: list[float], window: int) -> tuple[float, float, float]:
        n = len(prices)
        if n < window:
            return 0.0, 0.0, 0.0
        recent = prices[-window:]
        mean = sum(recent) / window
        variance = sum((x - mean) ** 2 for x in recent) / window
        std = math.sqrt(variance)
        return mean, mean + 2 * std, mean - 2 * std

    def _rsi(self, prices: list[float], window: int) -> float:
        if len(prices) < window + 1:
            return 50.0
        gains, losses = 0.0, 0.0
        for i in range(-window - 1, -1):
            change = prices[i + 1] - prices[i]
            if change > 0:
                gains += change
            else:
                losses -= change
        n = window
        avg_gain = gains / n
        avg_loss = losses / n
        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return 100.0 - (100.0 / (1.0 + rs))

    def _volatility(self, returns: list[float]) -> float:
        if len(returns) < 2:
            return 0.0
        mean = sum(returns) / len(returns)
        variance = sum((r - mean) ** 2 for r in returns) / len(returns)
        return math.sqrt(variance)
