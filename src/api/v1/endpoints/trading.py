from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from src.api.v1.dependencies import get_trading_engine
from src.trading.engine import TradingEngine

router = APIRouter(prefix="/trading", tags=["Trading"])


class PlaceOrderRequest(BaseModel):
    fund_id: int
    direction: str
    shares: float
    order_type: str = "market"
    limit_price: float | None = None


@router.get("/account")
async def get_account(
    user_id: int = Query(1),
    engine: TradingEngine = Depends(get_trading_engine),
):
    summary = await engine.get_portfolio_summary(user_id)
    return {"data": summary.account}


@router.get("/positions")
async def list_positions(
    user_id: int = Query(1),
    engine: TradingEngine = Depends(get_trading_engine),
):
    return {"data": await engine.get_positions(user_id)}


@router.get("/orders")
async def list_orders(
    user_id: int = Query(1),
    limit: int = Query(50, le=200),
    engine: TradingEngine = Depends(get_trading_engine),
):
    return {"data": await engine._order_repo.list_by_user(user_id, limit)}


@router.post("/orders")
async def place_order(
    body: PlaceOrderRequest,
    user_id: int = Query(1),
    engine: TradingEngine = Depends(get_trading_engine),
):
    result = await engine.place_order(
        user_id, body.fund_id, body.direction,
        Decimal(str(body.shares)), body.order_type,
        Decimal(str(body.limit_price)) if body.limit_price else None,
    )
    return {"data": result}


@router.post("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: int,
    user_id: int = Query(1),
    engine: TradingEngine = Depends(get_trading_engine),
):
    ok = await engine.cancel_order(order_id, user_id)
    return {"data": {"cancelled": ok}}


@router.get("/summary")
async def portfolio_summary(
    user_id: int = Query(1),
    engine: TradingEngine = Depends(get_trading_engine),
):
    summary = await engine.get_portfolio_summary(user_id)
    return {"data": summary}
