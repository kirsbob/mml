from fastapi import APIRouter, Depends, Query
from datetime import date
from decimal import Decimal
import dataclasses
from pydantic import BaseModel

from src.api.v1.dependencies import get_data_coordinator, get_pipeline_service
from src.core.config import settings
from src.core.container import container
from src.data.coordinator import DataCoordinator
from src.services.pipeline_service import PipelineService

router = APIRouter(prefix="/system", tags=["System"])


class CollectRequest(BaseModel):
    item_type: str = "funds"


class RunPipelineRequest(BaseModel):
    user_id: int | None = None
    collect_navs: bool | None = None
    send_email: bool | None = None


@router.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.app_version}


@router.get("/config")
async def get_config():
    return {
        "version": settings.app_version,
        "debug": settings.debug,
        "ai_provider": settings.ai_provider or "none",
        "smtp_enabled": settings.smtp_enabled,
        "scheduler_enabled": settings.scheduler_enabled,
        "auth_require_token": settings.auth_require_token,
        "collect_time": settings.pipeline_collect_time,
        "morning_time": settings.pipeline_morning_time,
        "midday_time": settings.pipeline_midday_time,
        "evening_time": settings.pipeline_evening_time,
        "smtp_from": settings.smtp_from or "",
        "smtp_to": settings.smtp_to or "",
        "pipeline_user_id": settings.pipeline_user_id,
    }


@router.post("/data/collect")
async def collect_data(
    body: CollectRequest,
    coordinator: DataCoordinator = Depends(get_data_coordinator),
):
    if body.item_type == "funds":
        result = await coordinator.collect_all_funds()
    elif body.item_type == "navs":
        results = await coordinator.collect_all_navs()
        return {"data": {
            "total": sum(r.total for r in results),
            "success": sum(r.success for r in results),
            "failed": sum(r.failed for r in results),
        }}
    elif body.item_type == "indices":
        result = await coordinator.collect_all_indices()
    elif body.item_type == "news":
        result = await coordinator.collect_news()
    elif body.item_type == "announcements":
        result = await coordinator.collect_announcements(["000043", "011036"])
    else:
        return {"data": None, "error": f"Unknown item_type: {body.item_type}"}
    return {"data": {"total": result.total, "success": result.success, "failed": result.failed}}


@router.post("/run-pipeline")
async def run_pipeline(
    body: RunPipelineRequest | None = None,
    pipeline: PipelineService = Depends(get_pipeline_service),
):
    body = body or RunPipelineRequest()
    result = await pipeline.run(
        user_id=body.user_id,
        collect_navs=body.collect_navs,
        send_email=body.send_email,
    )
    return {"data": result}


@router.get("/digest-preview")
async def digest_preview(
    user_id: int = Query(1),
    pipeline: PipelineService = Depends(get_pipeline_service),
):
    data = await pipeline.build_digest(user_id=user_id)
    return {"data": data}


@router.get("/logs")
async def list_logs(
    limit: int = Query(50, le=200),
    module: str | None = Query(None),
):
    from src.repository.log_repository import SystemLogRepository
    repo = SystemLogRepository(await container._get_session())
    logs = await repo.list(module=module) if module else await repo.list_all()
    logs = list(logs)[:limit]
    return {"data": [{"id": l.id, "level": l.level, "module": l.module, "action": l.action, "message": l.message, "created_at": str(l.created_at) if hasattr(l, "created_at") and l.created_at else ""} for l in logs]}


class BacktestRequest(BaseModel):
    fund_ids: list[int]
    weights: list[float]
    initial_capital: float = 100000
    start_date: str | None = None
    end_date: str | None = None
    rebalance_days: int = 90


@router.post("/backtest")
async def run_backtest(body: BacktestRequest):
    from src.analysis.backtest import BacktestEngine
    engine = BacktestEngine(
        nav_repo=await container.get_nav_repo(),
        fund_repo=await container.get_fund_repo(),
    )
    start = date.fromisoformat(body.start_date) if body.start_date else None
    end = date.fromisoformat(body.end_date) if body.end_date else None
    result = await engine.run(
        fund_ids=body.fund_ids,
        weights=[Decimal(str(w)) for w in body.weights],
        initial_capital=Decimal(str(body.initial_capital)),
        start_date=start,
        end_date=end,
        rebalance_freq_days=body.rebalance_days,
    )
    return {"data": dataclasses.asdict(result)}


class CompareBacktestRequest(BaseModel):
    fund_ids: list[int]
    initial_capital: float = 100000
    start_date: str | None = None
    end_date: str | None = None


@router.post("/backtest/compare")
async def compare_backtest_strategies(body: CompareBacktestRequest):
    """Compare multiple backtest strategies: equal-weight, risk-parity."""
    from src.analysis.backtest import BacktestEngine
    engine = BacktestEngine(
        nav_repo=await container.get_nav_repo(),
        fund_repo=await container.get_fund_repo(),
    )
    start = date.fromisoformat(body.start_date) if body.start_date else None
    end = date.fromisoformat(body.end_date) if body.end_date else None
    results = await engine.compare_strategies(
        fund_ids=body.fund_ids,
        initial_capital=Decimal(str(body.initial_capital)),
        start_date=start,
        end_date=end,
    )
    return {
        "data": {
            name: dataclasses.asdict(r) for name, r in results.items()
        },
        "comparison": {
            name: {
                "total_return": r.total_return,
                "sharpe": r.sharpe,
                "max_drawdown_pct": r.max_drawdown_pct,
            }
            for name, r in results.items()
        }
    }
