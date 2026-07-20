from __future__ import annotations

from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal, _safe_div


class PerformanceAnalyzer(Analyzer):
    name = "performance"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        prices = nav_slice.as_prices()
        returns = nav_slice.as_returns()
        metrics: dict[str, Any] = {}

        if len(prices) < 2:
            return AnalyzerResult(
                fund_id=nav_slice.fund_id,
                fund_code=nav_slice.fund_code,
                period=period,
                metrics={"return_rate": 0.0},
            )

        total_return = (prices[-1] - prices[0]) / prices[0]
        metrics["return_rate"] = _decimal(total_return)

        years = len(prices) / 252
        if years > 0:
            ann_ret = (prices[-1] / prices[0]) ** (1.0 / years) - 1.0
            metrics["annual_return"] = _decimal(ann_ret)
        else:
            metrics["annual_return"] = None

        metrics["cumulative_return"] = _decimal(prices[-1] / prices[0] - 1.0)

        if returns:
            wins = [r for r in returns if r > 0]
            losses = [r for r in returns if r < 0]
            metrics["win_rate"] = _decimal(_safe_div(len(wins), len(returns)))
            metrics["avg_win"] = _decimal(_safe_div(sum(wins), len(wins))) if wins else None
            metrics["avg_loss"] = _decimal(_safe_div(sum(losses), len(losses))) if losses else None
            metrics["profit_factor"] = _decimal(self._profit_factor(wins, losses))
            metrics["best_day"] = _decimal(max(returns)) if returns else None
            metrics["worst_day"] = _decimal(min(returns)) if returns else None
            metrics["avg_return"] = _decimal(sum(returns) / len(returns))

        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    def _profit_factor(self, wins: list[float], losses: list[float]) -> float:
        total_win = sum(wins)
        total_loss = abs(sum(losses))
        return _safe_div(total_win, total_loss, 0.0)
