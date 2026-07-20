from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.risk import RiskAlert, RiskRule
from src.repository.risk_repository import RiskAlertRepository, RiskRuleRepository
from src.services.risk_service import RiskService


@pytest.mark.asyncio
async def test_create_and_get_rule(db_session: AsyncSession) -> None:
    rule_repo = RiskRuleRepository(db_session)
    alert_repo = RiskAlertRepository(db_session)
    service = RiskService(rule_repo, alert_repo)

    rule = RiskRule(rule_type="max_position", name="Max Position Limit", params='{"max": 0.2}')
    created = await service.create_rule(rule)
    assert created.id > 0

    rules = await service.get_rules()
    assert len(rules) >= 1


@pytest.mark.asyncio
async def test_create_and_resolve_alert(db_session: AsyncSession) -> None:
    rule_repo = RiskRuleRepository(db_session)
    alert_repo = RiskAlertRepository(db_session)
    service = RiskService(rule_repo, alert_repo)

    alert = RiskAlert(
        user_id=1,
        alert_type="drawdown",
        severity="warning",
        title="Drawdown Alert",
    )
    created = await service.create_alert(alert)
    assert created.id > 0

    unresolved = await service.get_unresolved_alerts(1)
    assert len(unresolved) == 1

    resolved = await service.resolve_alert(created.id)
    assert resolved is True

    still_unresolved = await service.get_unresolved_alerts(1)
    assert len(still_unresolved) == 0
