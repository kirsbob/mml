from __future__ import annotations

from src.repository.risk_repository import RiskAlertRepository, RiskRuleRepository
from src.services.cache_service import CacheService


class RiskService:
    def __init__(
        self,
        rule_repo: RiskRuleRepository,
        alert_repo: RiskAlertRepository,
        cache: CacheService | None = None,
    ) -> None:
        self._rule_repo = rule_repo
        self._alert_repo = alert_repo
        self._cache = cache or CacheService()

    async def get_rules(self, user_id: int | None = None):
        if user_id:
            return await self._rule_repo.list_by_user(user_id)
        return await self._rule_repo.list_global()

    async def create_rule(self, rule):
        return await self._rule_repo.add(rule)

    async def update_rule(self, rule):
        return await self._rule_repo.update(rule)

    async def delete_rule(self, rule_id: int) -> bool:
        return await self._rule_repo.delete(rule_id)

    async def get_user_alerts(self, user_id: int):
        return await self._alert_repo.list_by_user(user_id)

    async def get_unresolved_alerts(self, user_id: int):
        return await self._alert_repo.list_unresolved(user_id)

    async def resolve_alert(self, alert_id: int) -> bool:
        return await self._alert_repo.resolve(alert_id)

    async def create_alert(self, alert):
        return await self._alert_repo.add(alert)
