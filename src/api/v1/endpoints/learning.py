from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from src.api.v1.dependencies import (
    container,
    get_nav_repo,
    get_parameter_optimizer,
    get_performance_tracker,
    get_suggestion_engine,
    get_trading_engine,
)
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.repository.nav_repository import NavHistoryRepository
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
    nav_repo: NavHistoryRepository = Depends(get_nav_repo),
):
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
    nav_repo: NavHistoryRepository = Depends(get_nav_repo),
):
    daily_returns = await tracker.compute_portfolio_daily_returns(
        trading_engine, nav_repo, user_id, days=30,
    )
    suggestions = await engine.generate_suggestions(
        daily_returns=daily_returns,
        trade_returns=None,
        current_threshold=threshold,
    )
    return {"data": suggestions}


@router.get("/advice-stats")
async def get_advice_stats(
    days: int = Query(90, ge=1, le=3650, description="统计天数范围"),
):
    """AI建议准确率统计（含执行/未执行分组）。"""
    from src.models.advice import RebalanceAdvice  # noqa: F811
    from src.repository.advice_repository import RebalanceAdviceRepository
    from src.services.decision_log import DecisionLogService

    repo = RebalanceAdviceRepository(await container._get_session())
    svc = DecisionLogService(repo)
    stats = await svc.get_stats(days=days)
    return {"data": stats.to_dict()}


@router.get("/decision-log")
async def get_decision_log(
    days: int = Query(90, ge=1, le=3650, description="天数范围"),
    limit: int = Query(100, ge=1, le=500),
    include_trend: bool = Query(False, description="包含月度趋势"),
):
    """AI建议决策日志明细。"""
    from src.models.advice import RebalanceAdvice  # noqa: F811
    from src.repository.advice_repository import RebalanceAdviceRepository
    from src.services.decision_log import DecisionLogService

    repo = RebalanceAdviceRepository(await container._get_session())
    svc = DecisionLogService(repo)

    entries = await svc.get_detailed_log(days=days, limit=limit)
    result: dict[str, Any] = {"entries": entries, "total": len(entries)}

    if include_trend:
        result["trend"] = await svc.get_trend(days=days)

    return result
