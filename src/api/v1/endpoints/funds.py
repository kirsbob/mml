from fastapi import APIRouter, Depends, Query

from src.api.v1.dependencies import get_fund_service, get_analysis_service
from src.services.analysis_service import AnalysisService
from src.services.fund_service import FundService

router = APIRouter(prefix="/funds", tags=["Funds"])


@router.get("")
async def list_funds(
    fund_type: str | None = Query(None, description="基金类型"),
    keyword: str | None = Query(None, description="搜索关键词"),
    fund_service: FundService = Depends(get_fund_service),
):
    if keyword:
        return {"data": await fund_service.search_funds(keyword)}
    return {"data": await fund_service.list_funds(fund_type)}


@router.get("/{fund_code}")
async def get_fund(
    fund_code: str,
    fund_service: FundService = Depends(get_fund_service),
):
    return {"data": await fund_service.get_fund_by_code(fund_code)}


@router.get("/{fund_code}/nav")
async def get_fund_nav(
    fund_code: str,
    limit: int = Query(100, ge=1, le=5000),
    fund_service: FundService = Depends(get_fund_service),
):
    fund = await fund_service.get_fund_by_code(fund_code)
    if not fund:
        return {"data": None, "error": "Fund not found"}
    navs = await fund_service.get_nav_history(fund.id, limit)
    return {"data": navs}


@router.get("/{fund_code}/analysis")
async def get_fund_analysis(
    fund_code: str,
    fund_service: FundService = Depends(get_fund_service),
    analysis_service: AnalysisService = Depends(get_analysis_service),
):
    fund = await fund_service.get_fund_by_code(fund_code)
    if not fund:
        return {"data": None, "error": "Fund not found"}
    return {"data": await analysis_service.get_fund_analysis(fund.id)}
