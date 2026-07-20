from __future__ import annotations

import pytest

from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine


@pytest.fixture
def tracker() -> PerformanceTracker:
    return PerformanceTracker()


@pytest.fixture
def optimizer(tracker: PerformanceTracker) -> ParameterOptimizer:
    return ParameterOptimizer(tracker)


@pytest.fixture
def engine(tracker: PerformanceTracker, optimizer: ParameterOptimizer) -> SuggestionEngine:
    return SuggestionEngine(tracker, optimizer)


class TestPerformanceMetrics:
    def test_empty_returns(self, tracker: PerformanceTracker) -> None:
        m = tracker.compute_metrics([])
        assert m.total_return == 0.0
        assert m.sharpe_ratio == 0.0

    def test_constant_positive_returns(self, tracker: PerformanceTracker) -> None:
        returns = [0.001] * 252
        m = tracker.compute_metrics(returns)
        assert m.total_return == pytest.approx(0.252, rel=0.1)

    def test_negative_returns(self, tracker: PerformanceTracker) -> None:
        returns = [-0.002] * 252
        m = tracker.compute_metrics(returns)
        assert m.total_return < 0

    def test_max_drawdown(self, tracker: PerformanceTracker) -> None:
        returns = [0.01, 0.02, -0.05, -0.03, 0.01, -0.02]
        m = tracker.compute_metrics(returns)
        assert m.max_drawdown_pct > 0

    def test_win_rate(self, tracker: PerformanceTracker) -> None:
        ret = [0.001] * 252
        trades = [0.05, -0.02, 0.03, -0.01, 0.02]
        m = tracker.compute_metrics(ret, trades)
        assert m.win_rate == 0.6  # 3 wins / 5 trades
        assert m.total_trades == 5
        assert m.winning_trades == 3
        assert m.losing_trades == 2

    def test_profit_factor(self, tracker: PerformanceTracker) -> None:
        ret = [0.001] * 252
        trades = [10.0, -2.0, 5.0, -3.0]
        m = tracker.compute_metrics(ret, trades)
        assert m.profit_factor == 3.0  # (10+5) / (2+3)

    def test_optimal_threshold_normal(self, tracker: PerformanceTracker) -> None:
        t = tracker.compute_optimal_threshold(0.15, 0.05)
        assert 0.05 <= t <= 0.15

    def test_optimal_threshold_high_vol(self, tracker: PerformanceTracker) -> None:
        t = tracker.compute_optimal_threshold(0.60, 0.05)
        assert t >= 0.05
        assert t <= 0.15

    def test_optimal_threshold_low_vol(self, tracker: PerformanceTracker) -> None:
        t = tracker.compute_optimal_threshold(0.05, 0.05)
        assert t >= 0.02

    @pytest.mark.asyncio
    async def test_snapshot_returns_dict(self, tracker: PerformanceTracker) -> None:
        from unittest.mock import AsyncMock

        mock_engine = AsyncMock()
        mock_engine.get_portfolio_summary.return_value.total_value = 100000
        mock_engine.get_portfolio_summary.return_value.account = {"cash_balance": 50000}
        mock_engine.get_portfolio_summary.return_value.total_return = -5000
        mock_engine.get_portfolio_summary.return_value.return_pct = -5.0
        mock_engine.get_portfolio_summary.return_value.position_count = 3

        snapshot = await tracker.track_portfolio_snapshot(1, mock_engine)
        assert snapshot["user_id"] == 1
        assert snapshot["total_value"] == 100000
        assert snapshot["position_count"] == 3


class TestParameterOptimizer:
    async def test_optimize_empty_returns(self, optimizer: ParameterOptimizer) -> None:
        result = await optimizer.optimize_rebalance_threshold([])
        assert result.suggested_threshold == 0.05
        assert result.confidence < 0.5

    async def test_optimize_normal(self, optimizer: ParameterOptimizer) -> None:
        returns = [0.001] * 100 + [-0.001] * 100
        result = await optimizer.optimize_rebalance_threshold(returns)
        assert 0.02 <= result.suggested_threshold <= 0.15
        assert result.market_regime in ("bull", "bear", "neutral", "volatile")

    async def test_optimize_volatile(self, optimizer: ParameterOptimizer) -> None:
        import random
        random.seed(42)
        returns = [random.uniform(-0.03, 0.03) for _ in range(100)]
        result = await optimizer.optimize_rebalance_threshold(returns)
        assert result.suggested_threshold > 0

    async def test_market_regime(self, optimizer: ParameterOptimizer) -> None:
        bull_returns = [0.003] * 30
        regime = await optimizer.analyze_market_regime(bull_returns)
        assert regime == "bull"

        bear_returns = [-0.002] * 30
        regime = await optimizer.analyze_market_regime(bear_returns)
        assert regime == "bear"

        volatile = [0.05, -0.04, 0.06, -0.05] * 10
        regime = await optimizer.analyze_market_regime(volatile)
        assert regime is not None


class TestSuggestionEngine:
    async def test_normal_no_suggestions(self, engine: SuggestionEngine) -> None:
        returns = [0.001] * 252
        suggestions = await engine.generate_suggestions(returns)
        assert len(suggestions) >= 1

    async def test_high_drawdown_suggestion(self, engine: SuggestionEngine) -> None:
        returns = [0.01] * 50 + [-0.02] * 50
        suggestions = await engine.generate_suggestions(returns)
        categories = [s["category"] for s in suggestions]
        assert "risk" in categories or "rebalance" in categories

    async def test_empty_returns(self, engine: SuggestionEngine) -> None:
        suggestions = await engine.generate_suggestions([])
        assert len(suggestions) >= 1

    async def test_suggestions_includes_action(self, engine: SuggestionEngine) -> None:
        returns = [0.001] * 30 + [-0.03, -0.02, -0.01, 0.01]
        suggestions = await engine.generate_suggestions(returns)
        for s in suggestions:
            assert "action" in s
            assert "title" in s
            assert "priority" in s

    async def test_low_win_rate_suggestion(self, engine: SuggestionEngine) -> None:
        returns = [0.001] * 252
        trades = [0.01, -0.02, -0.01, 0.005, -0.03, 0.02, -0.01, -0.02, 0.01, -0.015]
        suggestions = await engine.generate_suggestions(returns, trades)
        categories = [s["category"] for s in suggestions]
        assert "trading" in categories

    async def test_different_threshold_triggers(self, engine: SuggestionEngine) -> None:
        returns = [0.001] * 50
        s1 = await engine.generate_suggestions(returns, current_threshold=0.05)
        s2 = await engine.generate_suggestions(returns, current_threshold=0.10)
        assert len(s1) > 0
        assert len(s2) > 0
