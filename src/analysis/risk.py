from __future__ import annotations

import math
from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal, _safe_div


class RiskAnalyzer(Analyzer):
    name = "risk"

    RISK_FREE_RATE = 0.02

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        prices = nav_slice.as_prices()
        returns = nav_slice.as_returns()
        metrics: dict[str, Any] = {}

        if len(prices) < 2:
            return AnalyzerResult(
                fund_id=nav_slice.fund_id,
                fund_code=nav_slice.fund_code,
                period=period,
                metrics={"max_drawdown": None, "sharpe": None, "sharpe_note": "数据不足60个交易日"},
            )

        max_dd_float = self._max_drawdown(prices)
        metrics["max_drawdown"] = _decimal(max_dd_float)
        metrics["avg_drawdown"] = _decimal(self._avg_drawdown(prices))
        metrics["drawdown_days"] = self._drawdown_days(prices)

        var_95 = self._var(returns, 0.95)
        var_99 = self._var(returns, 0.99)
        metrics["var_95"] = _decimal(var_95)
        metrics["var_99"] = _decimal(var_99)
        metrics["cvar_95"] = _decimal(self._cvar(returns, 0.95))

        if returns:
            ann_return = self._annualized_return(prices)
            ann_vol = self._annualized_volatility(returns)
            if ann_vol is not None:
                metrics["sharpe"] = _decimal(self._sharpe(ann_return, ann_vol))
                metrics["sortino"] = _decimal(self._sortino(returns, ann_return))
                metrics["calmar"] = _decimal(self._calmar(ann_return, max_dd_float))
                metrics["downside_deviation"] = _decimal(self._downside_deviation(returns))
            else:
                metrics["sharpe"] = None
                metrics["sortino"] = None
                metrics["sharpe_note"] = "数据不足60个交易日"

        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    def _max_drawdown(self, prices: list[float]) -> float:
        peak = prices[0]
        max_dd = 0.0
        for p in prices:
            if p > peak:
                peak = p
            dd = (p - peak) / peak if peak != 0 else 0
            if dd < max_dd:
                max_dd = dd
        return max_dd

    def _avg_drawdown(self, prices: list[float]) -> float:
        peak = prices[0]
        dds: list[float] = []
        for p in prices:
            if p > peak:
                peak = p
            dd = (p - peak) / peak if peak != 0 else 0
            if dd < 0:
                dds.append(dd)
        if not dds:
            return 0.0
        return sum(dds) / len(dds)

    def _drawdown_days(self, prices: list[float]) -> int:
        peak = prices[0]
        dd_days = 0
        current_streak = 0
        for p in prices:
            if p >= peak:
                peak = p
                current_streak = 0
            else:
                current_streak += 1
                dd_days = max(dd_days, current_streak)
        return dd_days

    def _var(self, returns: list[float], confidence: float) -> float:
        if not returns:
            return 0.0
        sorted_rets = sorted(returns)
        idx = int(len(sorted_rets) * (1 - confidence))
        if idx >= len(sorted_rets):
            idx = len(sorted_rets) - 1
        return sorted_rets[idx]

    def _cvar(self, returns: list[float], confidence: float) -> float:
        if not returns:
            return 0.0
        sorted_rets = sorted(returns)
        idx = int(len(sorted_rets) * (1 - confidence))
        tail = sorted_rets[:idx] if idx > 0 else [sorted_rets[0]]
        return sum(tail) / len(tail)

    def _annualized_return(self, prices: list[float]) -> float:
        if len(prices) < 2 or prices[0] == 0:
            return 0.0
        total_return = prices[-1] / prices[0]
        years = len(prices) / 252
        if years <= 0:
            return 0.0
        return (total_return ** (1.0 / years)) - 1.0

    def _annualized_volatility(self, returns: list[float]) -> float | None:
        if len(returns) < 20:
            return None
        mean = sum(returns) / len(returns)
        variance = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
        return math.sqrt(variance) * math.sqrt(252)

    def _sharpe(self, ann_return: float, ann_vol: float | None) -> float | None:
        if ann_vol is None or ann_vol <= 0:
            return None
        return _safe_div(ann_return - self.RISK_FREE_RATE, ann_vol)

    def _sortino(self, returns: list[float], ann_return: float) -> float:
        dd = self._downside_deviation(returns)
        return _safe_div(ann_return - self.RISK_FREE_RATE, dd)

    def _calmar(self, ann_return: float, max_dd: float) -> float:
        if max_dd >= 0:
            return 0.0
        return _safe_div(ann_return - self.RISK_FREE_RATE, abs(max_dd))

    def _downside_deviation(self, returns: list[float], target: float = 0.0) -> float:
        if not returns:
            return 0.0
        downside = [(r - target) ** 2 for r in returns if r < target]
        if not downside:
            return 0.0
        return math.sqrt(sum(downside) / len(returns))
