from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from src.analysis.base import FundNavSlice
from src.models.analysis import FundAnalysis
from src.models.fund import Fund
from src.models.risk import RiskAlert, RiskRule
from src.repository.risk_repository import RiskAlertRepository, RiskRuleRepository

logger = logging.getLogger(__name__)

RULE_TYPES = {
    "max_drawdown",
    "min_sharpe",
    "max_volatility",
    "min_return",
    "max_var",
    "max_risk_level",
    "consecutive_loss",
    "max_position",
    "industry_limit",
    "take_profit",
    "stop_loss",
    "black_swan",
}


@dataclass
class RuleEvaluation:
    rule_id: int
    rule_name: str
    rule_type: str
    severity: str
    triggered: bool
    metric_value: Decimal | None = None
    threshold_value: Decimal | None = None
    message: str = ""


@dataclass
class RiskAssessmentResult:
    fund_id: int
    fund_code: str
    evaluations: list[RuleEvaluation] = field(default_factory=list)
    alert_count: int = 0
    max_severity: str = "ok"

    @property
    def triggered(self) -> list[RuleEvaluation]:
        return [e for e in self.evaluations if e.triggered]


class RiskEngine:
    def __init__(
        self,
        rule_repo: RiskRuleRepository,
        alert_repo: RiskAlertRepository,
    ) -> None:
        self._rule_repo = rule_repo
        self._alert_repo = alert_repo

    async def evaluate_fund(
        self,
        fund: Fund,
        analysis: FundAnalysis | None,
        nav_slice: FundNavSlice | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> RiskAssessmentResult:
        result = RiskAssessmentResult(fund_id=fund.id, fund_code=fund.code)
        rules = await self._rule_repo.list_enabled()
        fund_rules = [r for r in rules if r.user_id is None]
        user_rules = [r for r in rules if r.user_id is not None]

        all_rules = fund_rules + user_rules
        if not all_rules:
            return result

        merged = self._build_merged_metrics(analysis, metrics)

        for rule in all_rules:
            eval_result = self._evaluate_rule(rule, merged, nav_slice)
            result.evaluations.append(eval_result)
            if eval_result.triggered:
                result.alert_count += 1
                if self._severity_order(eval_result.severity) > self._severity_order(result.max_severity):
                    result.max_severity = eval_result.severity
                if rule.user_id is not None:
                    await self._create_alert(fund, rule, eval_result)

        logger.info(
            "Risk assessment for %s: %d alerts, max severity=%s",
            fund.code, result.alert_count, result.max_severity,
        )
        return result

    def _build_merged_metrics(
        self,
        analysis: FundAnalysis | None,
        metrics: dict[str, Any] | None,
    ) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        if analysis:
            for col in ("return_rate", "annual_return", "max_drawdown", "volatility", "sharpe", "win_rate", "avg_win", "avg_loss"):
                v = getattr(analysis, col, None)
                if v is not None:
                    merged[col] = float(v)
        if metrics:
            merged.update(metrics)
        return merged

    def _evaluate_rule(
        self,
        rule: RiskRule,
        metrics: dict[str, Any],
        nav_slice: FundNavSlice | None,
    ) -> RuleEvaluation:
        params: dict[str, Any] = {}
        if rule.params:
            try:
                params = json.loads(rule.params)
            except (json.JSONDecodeError, TypeError):
                params = {}

        threshold = params.get("threshold", 0.0)
        if isinstance(threshold, (int, float)):
            threshold_dec = Decimal(str(threshold))
        else:
            threshold_dec = Decimal("0")

        if rule.rule_type == "max_drawdown":
            val = metrics.get("max_drawdown")
            if val is not None and float(val) < -float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Max drawdown {val:.2%} exceeds threshold {threshold:.0%}",
                )
        elif rule.rule_type == "min_sharpe":
            val = metrics.get("sharpe")
            if val is not None and float(val) < float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Sharpe ratio {val:.2f} below threshold {threshold:.2f}",
                )
        elif rule.rule_type == "max_volatility":
            val = metrics.get("volatility_annual") or metrics.get("volatility")
            if val is not None and float(val) > float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Volatility {val:.2%} exceeds threshold {threshold:.0%}",
                )
        elif rule.rule_type == "min_return":
            val = metrics.get("return_rate")
            if val is not None and float(val) < float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Return {val:.2%} below threshold {threshold:.0%}",
                )
        elif rule.rule_type == "max_var":
            val = metrics.get("var_95")
            if val is not None and float(val) < -float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"VaR(95%) {val:.2%} exceeds threshold {threshold:.0%}",
                )
        elif rule.rule_type == "max_risk_level":
            val = metrics.get("risk_level")
            if val is not None and float(val) >= float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Risk level {val} meets/exceeds threshold {threshold}",
                )
        elif rule.rule_type == "consecutive_loss":
            if nav_slice:
                streak = self._max_consecutive_losses(nav_slice)
                if streak >= int(threshold):
                    return RuleEvaluation(
                        rule.id, rule.name, rule.rule_type, rule.severity, True,
                        metric_value=Decimal(str(streak)), threshold_value=threshold_dec,
                        message=f"Consecutive losses {streak} meets/exceeds threshold {int(threshold)}",
                    )
        elif rule.rule_type == "black_swan":
            if nav_slice and nav_slice.daily_returns:
                latest_ret = nav_slice.daily_returns[-1]
                if latest_ret is not None and abs(float(latest_ret)) > float(threshold):
                    return RuleEvaluation(
                        rule.id, rule.name, rule.rule_type, rule.severity, True,
                        metric_value=_to_decimal(latest_ret), threshold_value=threshold_dec,
                        message=f"Black swan: daily return {float(latest_ret):.2%} exceeds threshold {threshold:.0%}",
                    )
        elif rule.rule_type == "take_profit":
            val = metrics.get("return_rate")
            if val is not None and float(val) > float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Take profit: return {float(val):.2%} exceeds threshold {threshold:.0%}",
                )
        elif rule.rule_type == "stop_loss":
            val = metrics.get("return_rate")
            if val is not None and float(val) < -float(threshold):
                return RuleEvaluation(
                    rule.id, rule.name, rule.rule_type, rule.severity, True,
                    metric_value=_to_decimal(val), threshold_value=threshold_dec,
                    message=f"Stop loss: return {float(val):.2%} below threshold -{threshold:.0%}",
                )

        return RuleEvaluation(rule.id, rule.name, rule.rule_type, rule.severity, False)

    def _max_consecutive_losses(self, nav_slice: FundNavSlice) -> int:
        max_streak = 0
        current = 0
        for r in nav_slice.daily_returns:
            if r is not None and float(r) < 0:
                current += 1
                max_streak = max(max_streak, current)
            else:
                current = 0
        return max_streak

    async def _create_alert(self, fund: Fund, rule: RiskRule, evaluation: RuleEvaluation) -> RiskAlert:
        alert = RiskAlert(
            user_id=rule.user_id,
            alert_type=rule.rule_type,
            severity=evaluation.severity,
            title=evaluation.message,
            description=f"Rule '{rule.name}' triggered for fund {fund.code} ({fund.name})",
            related_funds=json.dumps([fund.code]),
            metric_value=evaluation.metric_value,
            threshold_value=evaluation.threshold_value,
        )
        return await self._alert_repo.add(alert)

    def _severity_order(self, severity: str) -> int:
        return {"ok": 0, "warning": 1, "error": 2, "critical": 3}.get(severity, 0)

    async def evaluate_portfolio_rules(
        self,
        user_id: int,
        positions: list[dict[str, Any]],
    ) -> list[RuleEvaluation]:
        """Evaluate portfolio-level rules (max_position, industry_limit)."""
        rules = await self._rule_repo.list_enabled()
        portfolio_rules = [r for r in rules if r.rule_type in ("max_position", "industry_limit") and r.user_id == user_id]
        triggers: list[tuple[RiskRule, RuleEvaluation]] = []

        for rule in portfolio_rules:
            params: dict[str, Any] = {}
            if rule.params:
                try:
                    params = json.loads(rule.params)
                except (json.JSONDecodeError, TypeError):
                    params = {}

            if rule.rule_type == "max_position":
                max_pct = float(params.get("threshold", 30))
                for p in positions:
                    w = p.get("current_value", 0)
                    total = sum(x.get("current_value", 0) for x in positions)
                    if total > 0:
                        pct = (w / total) * 100
                        if pct > max_pct:
                            evalu = RuleEvaluation(
                                rule.id, rule.name, rule.rule_type, rule.severity, True,
                                metric_value=Decimal(str(round(pct, 2))),
                                threshold_value=Decimal(str(max_pct)),
                                message=f"基金 {p.get('fund_code','')} 仓位 {pct:.1f}% 超过上限 {max_pct:.0f}%",
                            )
                            triggers.append((rule, evalu))

            elif rule.rule_type == "industry_limit":
                max_industry_pct = float(params.get("threshold", 50))
                industry: dict[str, float] = {}
                total = sum(x.get("current_value", 0) for x in positions)
                if total > 0:
                    for p in positions:
                        sec = p.get("sector", "其他") or "其他"
                        industry[sec] = industry.get(sec, 0) + (p.get("current_value", 0) / total * 100)
                    for sec, pct in industry.items():
                        if pct > max_industry_pct:
                            evalu = RuleEvaluation(
                                rule.id, rule.name, rule.rule_type, rule.severity, True,
                                metric_value=Decimal(str(round(pct, 2))),
                                threshold_value=Decimal(str(max_industry_pct)),
                                message=f"行业 {sec} 占比 {pct:.1f}% 超过上限 {max_industry_pct:.0f}%",
                            )
                            triggers.append((rule, evalu))

        result: list[RuleEvaluation] = []
        for rule, e in triggers:
            if e.triggered:
                await self._create_portfolio_alert(rule, e)
                result.append(e)
        return result

    async def _create_portfolio_alert(self, rule: RiskRule, evaluation: RuleEvaluation) -> RiskAlert:
        alert = RiskAlert(
            user_id=rule.user_id,
            alert_type=rule.rule_type,
            severity=evaluation.severity,
            title=evaluation.message,
            description=f"Portfolio rule '{rule.name}' triggered",
            metric_value=evaluation.metric_value,
            threshold_value=evaluation.threshold_value,
        )
        return await self._alert_repo.add(alert)


def _to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (ValueError, TypeError):
        return None
