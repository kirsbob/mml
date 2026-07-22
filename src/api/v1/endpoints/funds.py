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


@router.get("/snapshot/live")
async def get_live_snapshot(
    fund_codes: str = Query("", description="逗号分隔的基金代码"),
    fund_service: FundService = Depends(get_fund_service),
):
    """获取持仓基金的实时快照（ETF盘中价 + 普通基金盘中估值）。

    仅在中国 A 股交易时段（9:30-15:00 CST）有效，其他时段返回最新官方净值。
    """
    codes = [c.strip() for c in fund_codes.split(",") if c.strip()]
    if not codes:
        return {"data": {}, "message": "请提供 fund_codes 参数（逗号分隔）"}

    from src.data.realtime import RealtimeCollector
    collector = RealtimeCollector()

    # Get holdings info
    holdings = []
    for code in codes:
        fund = await fund_service.get_fund_by_code(code)
        if fund:
            holdings.append({"fund_code": code, "fund_id": fund.id})

    snaps = await collector.get_holdings_snapshot(holdings)

    # Fill in latest NAV from DB for any missing
    for code in codes:
        if code not in snaps:
            fund = await fund_service.get_fund_by_code(code)
            if fund:
                navs = await fund_service.get_nav_history(fund.id, 1)
                if navs:
                    snaps[code] = {
                        "fund_code": code,
                        "latest_nav": navs[0].get("unit_nav") if navs else None,
                        "nav_date": str(navs[0].get("nav_date", "")) if navs else "",
                        "source": "database",
                    }

    return {
        "data": {k: v.to_dict() if hasattr(v, "to_dict") else v for k, v in snaps.items()},
        "note": "实时估值仅交易时段有效，ETF实时价全时段可用。"
    }
