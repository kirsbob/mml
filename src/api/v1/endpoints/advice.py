from __future__ import annotations

import json
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from src.core.config import settings
from src.core.container import container

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/advice", tags=["AI Advice"])


@router.get("")
async def list_advice(
    fund_id: int | None = Query(None, description="按基金ID筛选"),
    limit: int = Query(20, ge=1, le=100),
):
    """AI建议列表（从数据库读取已存储的建议）"""
    try:
        repo = await container.get_advice_repo()
        if fund_id:
            records = await repo.list_by_fund(fund_id)
        else:
            from sqlalchemy import select

            session = await container._get_session()
            from src.models.advice import AIAdvice

            result = await session.execute(
                select(AIAdvice)
                .order_by(AIAdvice.created_at.desc())
                .limit(limit)
            )
            records = list(result.scalars().all())
        return {
            "data": [
                {
                    "id": r.id,
                    "fund_id": r.fund_id,
                    "advice_type": r.advice_type,
                    "reason": r.reason,
                    "risk": r.risk,
                    "confidence": float(r.confidence) if r.confidence else 0,
                    "estimated_return": float(r.estimated_return) if r.estimated_return else None,
                    "risk_level": r.risk_level,
                    "time_horizon": r.time_horizon,
                    "ai_model": r.ai_model,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in records
            ],
            "total": len(records),
        }
    except Exception as e:
        logger.exception("Failed to list advice")
        return {"data": [], "error": str(e)}


@router.get("/latest")
async def get_latest_advice(
    fund_id: int | None = Query(None, description="按基金ID筛选"),
):
    """最新AI建议"""
    try:
        repo = await container.get_advice_repo()
        if fund_id:
            record = await repo.get_latest_by_fund(fund_id)
        else:
            from sqlalchemy import select
            session = await container._get_session()
            from src.models.advice import AIAdvice
            result = await session.execute(
                select(AIAdvice).order_by(AIAdvice.created_at.desc()).limit(1)
            )
            record = result.scalar_one_or_none()

        if record is None:
            return {"data": None, "message": "暂无AI建议记录，请先运行分析流水线"}

        return {
            "data": {
                "id": record.id,
                "fund_id": record.fund_id,
                "advice_type": record.advice_type,
                "reason": record.reason,
                "risk": record.risk,
                "confidence": float(record.confidence) if record.confidence else 0,
                "estimated_return": float(record.estimated_return) if record.estimated_return else None,
                "risk_level": record.risk_level,
                "time_horizon": record.time_horizon,
                "ai_model": record.ai_model,
                "created_at": record.created_at.isoformat() if record.created_at else None,
            },
        }
    except Exception as e:
        logger.exception("Failed to get latest advice")
        return {"data": None, "error": str(e)}


@router.get("/rebalance")
async def get_rebalance_advice(
    portfolio_id: int = Query(1, description="组合ID"),
    force_regenerate: bool = Query(False, description="强制重新生成（忽略缓存）"),
):
    """调仓建议 - 使用 StrategyAgent 生成结构化调仓方案"""
    try:
        if not force_regenerate:
            repo = await container.get_rebalance_advice_repo()
            latest = await repo.get_latest_by_portfolio(portfolio_id)
            if latest:
                return {
                    "data": _rebalance_to_dict(latest),
                    "source": "cached",
                    "generated_at": latest.created_at.isoformat() if latest.created_at else None,
                }

        manager = container.get_manager_agent()
        result = await manager.process({
            "task_type": "rebalance",
            "portfolio_id": portfolio_id,
            "context": {},
        })

        if not result.success:
            return {"data": None, "error": result.error, "message": "调仓建议生成失败"}

        agent_results = result.data if isinstance(result.data, dict) else {}
        strategy_data: dict[str, Any] = {}
        if "strategy" in agent_results:
            sr = agent_results["strategy"]
            if hasattr(sr, "data"):
                strategy_data = sr.data if isinstance(sr.data, dict) else {}
            else:
                strategy_data = sr if isinstance(sr, dict) else {}

        return {
            "data": {
                "strategy": strategy_data.get("strategy", ""),
                "market_regime": strategy_data.get("market_regime", "neutral"),
                "rebalance_suggestions": strategy_data.get("rebalance_suggestions", []),
                "asset_allocation": strategy_data.get("asset_allocation", {}),
                "risk_assessment": strategy_data.get("risk_assessment", ""),
                "confidence": strategy_data.get("confidence", 0.5),
                "summary": strategy_data.get("summary", ""),
                "disclaimer": "本建议仅供决策参考，不构成投资建议，不保证收益。是否执行调仓由用户自行决定。",
            },
            "source": "generated",
        }
    except Exception as e:
        logger.exception("Failed to generate rebalance advice")
        return {"data": None, "error": str(e)}


@router.post("/ask")
async def ask_ai(
    question: str = Query(..., description="投资相关问题"),
    context_json: str | None = Query(None, alias="context", description="额外的JSON上下文"),
):
    """AI问答 - 使用 ResearchAgent 回答投资问题"""
    import logging as _log

    if not question or not question.strip():
        return {"data": None, "error": "问题不能为空"}

    ctx: dict[str, Any] = {}
    if context_json:
        try:
            ctx = json.loads(context_json)
        except json.JSONDecodeError:
            return {"data": None, "error": "context 参数必须是有效的 JSON 字符串"}

    try:
        from src.agent.research import ResearchAgent

        llm = container._resolve_llm()
        agent = ResearchAgent(llm=llm)

        result = await agent.process({
            "context": {
                "market": ctx.get("market", {}),
                "news": ctx.get("news", {}),
                "fund": ctx.get("fund", {}),
                "macro": ctx.get("macro", {}),
                "risk": ctx.get("risk", {}),
                "sentiment": ctx.get("sentiment", {}),
            },
            "question": question,
        })

        if not result.success:
            return {"data": None, "error": result.error or "分析失败"}

        answer_data = result.data if isinstance(result.data, dict) else {"summary": str(result.data)}

        return {
            "question": question,
            "answer": answer_data.get("summary", ""),
            "detail": {
                "market_review": answer_data.get("market_review", ""),
                "fund_review": answer_data.get("fund_review", ""),
                "macro_overview": answer_data.get("macro_overview", ""),
                "key_findings": answer_data.get("key_findings", []),
                "risks_to_watch": answer_data.get("risks_to_watch", []),
            },
            "confidence": answer_data.get("confidence", result.confidence),
            "disclaimer": "本回答仅供决策参考，不构成投资建议，不保证收益。",
            "source": "llm" if llm else "rule_based",
        }
    except Exception as e:
        _log.getLogger(__name__).exception("AI问答失败")
        return {"data": None, "error": str(e)}


def _rebalance_to_dict(r: Any) -> dict[str, Any]:
    proposed = []
    if r.proposed_allocation:
        try:
            proposed = json.loads(r.proposed_allocation)
        except (json.JSONDecodeError, TypeError):
            proposed = []

    trade_plan = []
    if r.trade_plan:
        try:
            trade_plan = json.loads(r.trade_plan)
        except (json.JSONDecodeError, TypeError):
            trade_plan = []

    return {
        "id": r.id,
        "portfolio_id": r.portfolio_id,
        "advice_type": r.advice_type,
        "reason": r.reason,
        "risk": r.risk,
        "confidence": float(r.confidence) if r.confidence else 0,
        "proposed_allocation": proposed,
        "trade_plan": trade_plan,
        "current_cash_pct": float(r.current_cash_pct) if r.current_cash_pct else None,
        "proposed_cash_pct": float(r.proposed_cash_pct) if r.proposed_cash_pct else None,
        "estimated_cost": float(r.estimated_cost) if r.estimated_cost else None,
        "expected_improvement": r.expected_improvement,
        "status": r.status,
        "direction": r.direction,
        "fund_code": r.fund_code,
        "outcome_verdict": r.outcome_verdict,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.post("/rebalance/{advice_id}/mark")
async def mark_rebalance_status(
    advice_id: int,
    status: str = Query(..., pattern="^(executed|skipped)$", description="executed=已执行, skipped=已跳过"),
):
    """标记调仓建议的执行状态（用户是否采纳了AI建议）。"""
    try:
        repo = await container.get_rebalance_advice_repo()
        record = await repo.get(advice_id)
        if record is None:
            raise HTTPException(status_code=404, detail="调仓建议不存在")

        from datetime import timezone as tz

        record.status = status
        if status == "executed":
            record.nav_at_generation = record.nav_at_generation or (
                await _get_latest_nav(record.fund_code) if record.fund_code else None
            )
        await repo._session.commit()

        logger.info("Rebalance advice %d marked as %s", advice_id, status)
        return {
            "data": {
                "id": advice_id,
                "status": status,
                "message": f"已标记为 {status}",
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to mark rebalance advice")
        raise HTTPException(status_code=500, detail=str(e))


async def _get_latest_nav(fund_code: str) -> Decimal | None:
    try:
        from src.repository.fund_repository import FundRepository
        from src.repository.nav_repository import NavHistoryRepository

        session = await container._get_session()
        fund_repo = FundRepository(session)
        nav_repo = NavHistoryRepository(session)
        fund = await fund_repo.get_by_code(fund_code)
        if fund:
            nav = await nav_repo.get_latest_nav(fund.id)
            return nav.unit_nav if nav else None
    except Exception:
        pass
    return None
