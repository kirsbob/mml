from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from src.api.v1.dependencies import get_risk_service
from src.models.risk import RiskRule
from src.services.risk_service import RiskService

router = APIRouter(prefix="/risk", tags=["Risk"])


class CreateRuleRequest(BaseModel):
    name: str
    rule_type: str
    threshold: float = 0.0
    severity: str = "warning"
    user_id: int | None = None


class UpdateRuleRequest(BaseModel):
    name: str | None = None
    threshold: float | None = None
    severity: str | None = None
    enabled: bool | None = None


@router.get("/rules")
async def list_rules(
    user_id: int | None = Query(None),
    risk_service: RiskService = Depends(get_risk_service),
):
    return {"data": await risk_service.get_rules(user_id)}


@router.post("/rules")
async def create_rule(
    body: CreateRuleRequest,
    risk_service: RiskService = Depends(get_risk_service),
):
    rule = RiskRule(
        user_id=body.user_id,
        name=body.name,
        rule_type=body.rule_type,
        severity=body.severity,
        params=f'{{"threshold": {body.threshold}}}',
    )
    return {"data": await risk_service.create_rule(rule)}


@router.delete("/rules/{rule_id}")
async def delete_rule(
    rule_id: int,
    risk_service: RiskService = Depends(get_risk_service),
):
    ok = await risk_service.delete_rule(rule_id)
    return {"data": {"deleted": ok}}


@router.get("/alerts")
async def list_alerts(
    user_id: int = Query(1),
    unresolved: bool = Query(False),
    risk_service: RiskService = Depends(get_risk_service),
):
    if unresolved:
        return {"data": await risk_service.get_unresolved_alerts(user_id)}
    return {"data": await risk_service.get_user_alerts(user_id)}


@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: int,
    risk_service: RiskService = Depends(get_risk_service),
):
    ok = await risk_service.resolve_alert(alert_id)
    return {"data": {"resolved": ok}}
