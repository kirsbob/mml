from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from src.learning.performance import PerformanceTracker

logger = logging.getLogger(__name__)


@dataclass
class OptimizationResult:
    suggested_threshold: float = 0.05
    suggested_max_drawdown: float = 0.25
    suggested_max_volatility: float = 0.30
    suggested_min_sharpe: float = 0.5
    market_regime: str = "neutral"  # bull / bear / volatile / neutral
    confidence: float = 0.5
    reason: str = ""


class ParameterOptimizer:
    def __init__(self, performance_tracker: PerformanceTracker) -> None:
        self._tracker = performance_tracker

    async def analyze_market_regime(
        self,
        daily_returns: list[float],
    ) -> str:
        if len(daily_returns) < 20:
            return "neutral"

        recent = daily_returns[-20:]
        avg_return = sum(recent) / len(recent)
        variance = sum((r - avg_return) ** 2 for r in recent) / len(recent)
        vol = variance ** 0.5 * (252 ** 0.5)

        if vol > 0.4:
            return "volatile"
        if avg_return > 0.002:
            return "bull"
        if avg_return < -0.001:
            return "bear"
        return "neutral"

    async def optimize_rebalance_threshold(
        self,
        daily_returns: list[float],
        base_threshold: float = 0.05,
    ) -> OptimizationResult:
        regime = await self.analyze_market_regime(daily_returns)

        if len(daily_returns) < 20:
            return OptimizationResult(
                suggested_threshold=base_threshold,
                market_regime=regime,
                confidence=0.3,
                reason="数据不足，使用默认阈值",
            )

        recent = daily_returns[-20:]
        avg_ret = sum(recent) / len(recent)
        variance = sum((r - avg_ret) ** 2 for r in recent) / len(recent)
        vol = variance ** 0.5 * (252 ** 0.5)

        threshold = self._tracker.compute_optimal_threshold(vol, base_threshold)

        if regime == "volatile":
            max_dd = 0.30
            max_vol = 0.40
            min_sharpe = 0.3
            reason = f"高波动市场（波动率 {vol:.1%}），建议放宽阈值至 {threshold:.1%}"
        elif regime == "bear":
            max_dd = 0.20
            max_vol = 0.25
            min_sharpe = 0.5
            reason = f"熊市环境，建议收紧风控，阈值调整为 {threshold:.1%}"
        elif regime == "bull":
            max_dd = 0.25
            max_vol = 0.30
            min_sharpe = 0.8
            reason = f"牛市环境，建议提高 Sharpe 要求，阈值调整为 {threshold:.1%}"
        else:
            max_dd = 0.25
            max_vol = 0.30
            min_sharpe = 0.5
            reason = f"中性市场，保持默认参数，阈值 {threshold:.1%}"

        confidence = min(0.9, 0.3 + len(daily_returns) / 500 * 0.6)
        return OptimizationResult(
            suggested_threshold=round(threshold, 4),
            suggested_max_drawdown=max_dd,
            suggested_max_volatility=max_vol,
            suggested_min_sharpe=min_sharpe,
            market_regime=regime,
            confidence=round(confidence, 2),
            reason=reason,
        )
