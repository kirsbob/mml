from __future__ import annotations

from typing import Any

from src.analysis.base import AnalysisPeriod, Analyzer, AnalyzerResult, FundNavSlice, _decimal


class FundamentalAnalyzer(Analyzer):
    name = "fundamental"

    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        prices = nav_slice.as_prices()
        returns = nav_slice.as_returns()
        metrics: dict[str, Any] = {}

        if len(prices) < 2:
            return AnalyzerResult(
                fund_id=nav_slice.fund_id,
                fund_code=nav_slice.fund_code,
                period=period,
                metrics={"score": 50.0, "risk_level": 3},
            )

        stability = self._stability_score(prices)
        ret_score = self._return_score(prices)
        risk_score = self._risk_score(prices)
        consistency = self._consistency_score(returns)

        score = round(stability * 0.25 + ret_score * 0.30 + risk_score * 0.25 + consistency * 0.20, 2)
        score = max(0, min(100, score))

        metrics["score"] = score
        metrics["stability_score"] = _decimal(stability)
        metrics["return_score"] = _decimal(ret_score)
        metrics["risk_score"] = _decimal(risk_score)
        metrics["consistency_score"] = _decimal(consistency)
        metrics["nav_count"] = len(prices)
        metrics["data_days"] = len(nav_slice.nav_dates)

        if score >= 80:
            metrics["risk_level"] = 1
            metrics["grade"] = "A"
        elif score >= 65:
            metrics["risk_level"] = 2
            metrics["grade"] = "B"
        elif score >= 50:
            metrics["risk_level"] = 3
            metrics["grade"] = "C"
        elif score >= 35:
            metrics["risk_level"] = 4
            metrics["grade"] = "D"
        else:
            metrics["risk_level"] = 5
            metrics["grade"] = "E"

        return AnalyzerResult(
            fund_id=nav_slice.fund_id,
            fund_code=nav_slice.fund_code,
            period=period,
            metrics=metrics,
        )

    def _stability_score(self, prices: list[float]) -> float:
        if len(prices) < 10:
            return 50.0
        returns = [(prices[i] - prices[i - 1]) / prices[i - 1] for i in range(1, len(prices))]
        mean = sum(returns) / len(returns)
        variance = sum((r - mean) ** 2 for r in returns) / len(returns)
        cv = variance ** 0.5 / abs(mean) if mean != 0 else 10
        score = max(0, 100 - min(cv * 20, 100))
        return score

    def _return_score(self, prices: list[float]) -> float:
        if len(prices) < 2 or prices[0] == 0:
            return 50.0
        total_ret = (prices[-1] / prices[0]) - 1.0
        score = 50 + total_ret * 100
        return max(0, min(100, score))

    def _risk_score(self, prices: list[float]) -> float:
        peak = prices[0]
        max_dd = 0.0
        for p in prices:
            if p > peak:
                peak = p
            dd = (peak - p) / peak
            if dd > max_dd:
                max_dd = dd
        if max_dd <= 0.05:
            return 90
        if max_dd <= 0.10:
            return 80
        if max_dd <= 0.20:
            return 65
        if max_dd <= 0.30:
            return 50
        if max_dd <= 0.40:
            return 35
        return 20

    def _consistency_score(self, returns: list[float]) -> float:
        if len(returns) < 10:
            return 50.0
        wins = sum(1 for r in returns if r > 0)
        win_rate = wins / len(returns)
        return win_rate * 100
