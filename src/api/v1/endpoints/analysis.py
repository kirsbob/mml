from fastapi import APIRouter, Depends, Query

from src.api.v1.dependencies import get_fund_service, get_analysis_service
from src.services.analysis_service import AnalysisService
from src.services.fund_service import FundService

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.get("/market")
async def get_market_analysis(
    analysis_type: str = Query("daily", description="daily/weekly/monthly"),
    analysis_service: AnalysisService = Depends(get_analysis_service),
):
    return {"data": await analysis_service.get_market_analysis(analysis_type)}


@router.get("/macro")
async def get_macro_analysis(
    analysis_type: str = Query("daily", description="daily/weekly/monthly"),
    analysis_service: AnalysisService = Depends(get_analysis_service),
):
    return {"data": await analysis_service.get_macro_analysis(analysis_type)}


@router.get("/fund/{fund_code}")
async def get_fund_analysis(
    fund_code: str,
    fund_service: FundService = Depends(get_fund_service),
    analysis_service: AnalysisService = Depends(get_analysis_service),
):
    fund = await fund_service.get_fund_by_code(fund_code)
    if not fund:
        return {"data": None, "error": "Fund not found"}
    return {"data": await analysis_service.get_fund_analysis(fund.id)}
