from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.analysis.base import AnalysisPeriod
from src.analysis.engine import AnalysisEngine
from src.analysis.rebalance_engine import RebalanceEngine
from src.api.v1.dependencies import (
    get_analysis_engine,
    get_fund_service,
    get_portfolio_service,
    get_rebalance_engine,
)
from src.models.portfolio import Portfolio, PortfolioFund
from src.services.fund_service import FundService
from src.services.portfolio_service import PortfolioService

router = APIRouter(prefix="/portfolios", tags=["Portfolio"])


class CreatePortfolioRequest(BaseModel):
    name: str
    investment_goal: str | None = None
    risk_tolerance: str | None = None


class AddFundRequest(BaseModel):
    fund_code: str
    target_pct: float
    lower_bound: float | None = None
    upper_bound: float | None = None


class RebalanceRequest(BaseModel):
    threshold: float = 0.05
    method: str = "threshold"
    total_value: float | None = None


class AnalyzeRequest(BaseModel):
    period: str = "1y"


@router.get("")
async def list_portfolios(
    user_id: int = 1,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    return {"data": await portfolio_service.list_user_portfolios(user_id)}


@router.post("")
async def create_portfolio(
    body: CreatePortfolioRequest,
    user_id: int = 1,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    p = Portfolio(user_id=user_id, name=body.name, investment_goal=body.investment_goal, risk_tolerance=body.risk_tolerance)
    return {"data": await portfolio_service.create_portfolio(p)}


@router.get("/{portfolio_id}")
async def get_portfolio(
    portfolio_id: int,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    return {"data": await portfolio_service.get_portfolio(portfolio_id)}


@router.delete("/{portfolio_id}")
async def delete_portfolio(
    portfolio_id: int,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    p = await portfolio_service.get_portfolio(portfolio_id)
    if not p:
        return {"data": None, "error": "Portfolio not found"}
    from src.repository.portfolio_repository import PortfolioRepository
    repo = PortfolioRepository(portfolio_service._portfolio_repo._session)
    await repo.update_fields(portfolio_id, is_active=False)
    return {"data": {"deleted": True}}


@router.post("/{portfolio_id}/funds")
async def add_fund_to_portfolio(
    portfolio_id: int,
    body: AddFundRequest,
    fund_service: FundService = Depends(get_fund_service),
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    fund = await fund_service.get_fund_by_code(body.fund_code)
    if not fund:
        return {"data": None, "error": "Fund not found"}
    from src.repository.portfolio_repository import PortfolioFundRepository
    repo = PortfolioFundRepository(portfolio_service._portfolio_repo._session)
    pf = PortfolioFund(
        portfolio_id=portfolio_id,
        fund_id=fund.id,
        target_pct=Decimal(str(body.target_pct)),
        lower_bound=Decimal(str(body.lower_bound)) if body.lower_bound is not None else None,
        upper_bound=Decimal(str(body.upper_bound)) if body.upper_bound is not None else None,
    )
    return {"data": await repo.add(pf)}


@router.get("/{portfolio_id}/holdings")
async def get_portfolio_holdings(
    portfolio_id: int,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
):
    return {"data": await portfolio_service.get_portfolio_funds(portfolio_id)}


@router.post("/{portfolio_id}/rebalance")
async def rebalance_portfolio(
    portfolio_id: int,
    body: RebalanceRequest,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
    rebalance_engine: RebalanceEngine = Depends(get_rebalance_engine),
):
    portfolio = await portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        return {"data": None, "error": "Portfolio not found"}
    pfs = await portfolio_service.get_portfolio_funds(portfolio_id)
    suggestion = await rebalance_engine.suggest_rebalance(
        portfolio, pfunds=pfs,
        threshold=Decimal(str(body.threshold)),
        method=body.method,
    )
    return {"data": suggestion.to_standard_json()}


@router.post("/{portfolio_id}/analyze")
async def analyze_portfolio(
    portfolio_id: int,
    body: AnalyzeRequest,
    portfolio_service: PortfolioService = Depends(get_portfolio_service),
    analysis_engine: AnalysisEngine = Depends(get_analysis_engine),
):
    portfolio = await portfolio_service.get_portfolio(portfolio_id)
    if not portfolio:
        return {"data": None, "error": "Portfolio not found"}
    pfs = await portfolio_service.get_portfolio_funds(portfolio_id)
    from src.repository.fund_repository import FundRepository
    repo = FundRepository(portfolio_service._portfolio_repo._session)
    results = []
    for pf in pfs:
        fund = await repo.get(pf.fund_id)
        if fund:
            result = await analysis_engine.analyze_fund(fund, AnalysisPeriod(body.period))
            results.append({
                "fund_code": fund.code,
                "fund_name": fund.name,
                "alerts": result.alerts,
                "max_risk_severity": result.max_risk_severity,
                "errors": result.errors,
            })
    return {"data": results}
