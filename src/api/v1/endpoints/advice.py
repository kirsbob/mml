from fastapi import APIRouter, Depends

router = APIRouter(prefix="/advice", tags=["AI Advice"])


@router.get("")
async def list_advice():
    """AI建议列表"""
    return {"data": [], "message": "AI advice requires LLM provider configuration"}


@router.get("/latest")
async def get_latest_advice():
    """最新AI建议"""
    return {"data": None, "message": "AI advice requires LLM provider configuration"}


@router.get("/rebalance")
async def get_rebalance_advice():
    """调仓建议"""
    return {"data": None, "message": "Rebalance advice requires AI analysis"}


@router.post("/ask")
async def ask_ai():
    """AI问答"""
    return {"data": None, "message": "AI chat requires LLM provider configuration"}
