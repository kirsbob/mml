from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from src.api.v1.dependencies import (
    container,
    get_parameter_optimizer,
    get_performance_tracker,
    get_suggestion_engine,
    get_trading_engine,
)
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.trading.engine import TradingEngine

router = APIRouter(prefix="/learning", tags=["Auto Learning"])


@router.get("/metrics")
async def get_metrics(
    user_id: int = Query(1),
    tracker: PerformanceTracker = Depends(get_performance_tracker),
    engine: TradingEngine = Depends(get_trading_engine),
):
    snapshot = await tracker.track_portfolio_snapshot(user_id, engine)
    return {"data": snapshot}


@router.get("/optimize")
async def optimize_parameters(
    user_id: int = Query(1),
    threshold: float = Query(0.05),
    optimizer: ParameterOptimizer = Depends(get_parameter_optimizer),
    tracker: PerformanceTracker = Depends(get_performance_tracker),
    trading_engine: TradingEngine = Depends(get_trading_engine),
):
    nav_repo = await container.get_nav_repo()
    daily_returns = await tracker.compute_portfolio_daily_returns(
        trading_engine, nav_repo, user_id, days=30,
    )
    result = await optimizer.optimize_rebalance_threshold(
        daily_returns=daily_returns, base_threshold=threshold,
    )
    return {"data": {
        "current_threshold": threshold,
        "suggested_threshold": result.suggested_threshold,
        "market_regime": result.market_regime,
        "confidence": result.confidence,
        "reason": result.reason,
        "data_points": len(daily_returns),
    }}


@router.get("/suggestions")
async def get_suggestions(
    user_id: int = Query(1),
    threshold: float = Query(0.05),
    engine: SuggestionEngine = Depends(get_suggestion_engine),
    tracker: PerformanceTracker = Depends(get_performance_tracker),
    trading_engine: TradingEngine = Depends(get_trading_engine),
):
    nav_repo = await container.get_nav_repo()
    daily_returns = await tracker.compute_portfolio_daily_returns(
        trading_engine, nav_repo, user_id, days=30,
    )
    suggestions = await engine.generate_suggestions(
        daily_returns=daily_returns,
        trade_returns=None,
        current_threshold=threshold,
    )
    return {"data": suggestions}
