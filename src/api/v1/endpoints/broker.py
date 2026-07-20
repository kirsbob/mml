from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from src.api.v1.dependencies import get_manual_broker
from src.broker.manual import ManualBroker

router = APIRouter(prefix="/trading/manual", tags=["Manual Trading"])


@router.get("/instructions")
async def list_instructions(
    user_id: int = Query(1),
    broker: ManualBroker = Depends(get_manual_broker),
):
    return {"data": await broker.get_pending_instructions(user_id)}


@router.get("/generate")
async def generate_instructions(
    user_id: int = Query(1),
    broker: ManualBroker = Depends(get_manual_broker),
):
    await broker.save_daily_instructions(user_id)
    return {"data": await broker.get_pending_instructions(user_id)}


class MarkInstructionRequest(BaseModel):
    status: str
    notes: str = ""


@router.post("/instructions/{instruction_id}")
async def mark_instruction(
    instruction_id: int,
    body: MarkInstructionRequest,
    user_id: int = Query(1),
    broker: ManualBroker = Depends(get_manual_broker),
):
    ok = await broker.mark_instruction(instruction_id, body.status, body.notes)
    return {"data": {"success": ok}}


@router.post("/orders")
async def place_manual_order(
    fund_id: int,
    direction: str,
    shares: float,
    user_id: int = Query(1),
    order_type: str = Query("market"),
    broker: ManualBroker = Depends(get_manual_broker),
):
    from decimal import Decimal
    result = await broker.place_order(user_id, fund_id, direction, Decimal(str(shares)), order_type)
    return {"data": result}


@router.get("/report")
async def daily_trade_report(
    user_id: int = Query(1),
    broker: ManualBroker = Depends(get_manual_broker),
):
    instructions = await broker.get_pending_instructions(user_id)
    executed = [i for i in instructions if i["status"] == "executed"]
    pending = [i for i in instructions if i["status"] == "pending"]
    return {
        "data": {
            "total": len(instructions),
            "executed": len(executed),
            "pending": len(pending),
            "pending_list": pending[:10],
            "message": f"今日待执行 {len(pending)} 笔，已执行 {len(executed)} 笔",
        }
    }
