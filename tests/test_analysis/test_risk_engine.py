from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.analysis.base import FundNavSlice
from src.analysis.risk_engine import RiskEngine
from src.models.analysis import FundAnalysis
from src.models.fund import Fund, FundStatus, FundType
from src.models.risk import RiskAlert, RiskRule
from src.repository.risk_repository import RiskAlertRepository, RiskRuleRepository


@pytest.fixture
async def repos(db_session: AsyncSession) -> tuple[RiskRuleRepository, RiskAlertRepository]:
    return RiskRuleRepository(db_session), RiskAlertRepository(db_session)


@pytest.fixture
async def engine(repos) -> RiskEngine:
    rule_repo, alert_repo = repos
    return RiskEngine(rule_repo, alert_repo)


def _make_nav_slice(prices: list[float], returns: list[float | None] | None = None) -> FundNavSlice:
    today = date.today()
    n = len(prices)
    r = returns if returns is not None else [None] * n
    return FundNavSlice(
        nav_dates=[today - timedelta(days=n - i - 1) for i in range(n)],
        unit_navs=[Decimal(str(p)) for p in prices],
        daily_returns=[Decimal(str(v)) if v is not None else None for v in r],
        fund_id=1,
        fund_code="110011",
    )


@pytest.fixture
async def fund(db_session: AsyncSession) -> Fund:
    f = Fund(code="110011", name="Test Fund", fund_type=FundType.MIXED, status=FundStatus.ACTIVE)
    db_session.add(f)
    await db_session.commit()
    await db_session.refresh(f)
    return f


# --- create rules ---

async def _add_rule(repo: RiskRuleRepository, rule_type: str, threshold: float, severity: str = "warning", user_id: int | None = None) -> RiskRule:
    rule = RiskRule(
        user_id=user_id,
        rule_type=rule_type,
        name=f"Test {rule_type}",
        params=json.dumps({"threshold": threshold}),
        severity=severity,
    )
    return await repo.add(rule)


# --- tests ---


@pytest.mark.asyncio
async def test_no_rules_no_alerts(engine: RiskEngine, fund: Fund) -> None:
    result = await engine.evaluate_fund(fund, None)
    assert result.alert_count == 0
    assert result.max_severity == "ok"
    assert len(result.triggered) == 0


@pytest.mark.asyncio
async def test_max_drawdown_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, alert_repo = repos
    await _add_rule(rule_repo, "max_drawdown", 0.15, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.20"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 1
    assert "drawdown" in result.triggered[0].message.lower()


@pytest.mark.asyncio
async def test_max_drawdown_no_trigger(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_drawdown", 0.25, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.20"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 0


@pytest.mark.asyncio
async def test_min_sharpe_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "min_sharpe", 1.0, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", sharpe=Decimal("0.5"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_max_volatility_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_volatility", 0.25, user_id=1)
    metrics = {"volatility_annual": 0.35}
    result = await engine.evaluate_fund(fund, None, metrics=metrics)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_min_return_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "min_return", -0.05, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", return_rate=Decimal("-0.10"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_max_var_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_var", 0.03, user_id=1)
    metrics = {"var_95": -0.05}
    result = await engine.evaluate_fund(fund, None, metrics=metrics)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_max_risk_level_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_risk_level", 4, user_id=1)
    metrics = {"risk_level": 5}
    result = await engine.evaluate_fund(fund, None, metrics=metrics)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_consecutive_loss_triggers(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "consecutive_loss", 3, user_id=1)
    returns = [None, 0.01, -0.01, -0.02, -0.01, 0.01, -0.01]
    nav_slice = _make_nav_slice([1.0, 1.01, 1.0, 0.98, 0.97, 0.98, 0.97], returns=returns)
    result = await engine.evaluate_fund(fund, None, nav_slice=nav_slice)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_consecutive_loss_no_trigger(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "consecutive_loss", 5, user_id=1)
    returns = [None, 0.01, -0.01, -0.02, -0.01, 0.01, -0.01]
    nav_slice = _make_nav_slice([1.0, 1.01, 1.0, 0.98, 0.97, 0.98, 0.97], returns=returns)
    result = await engine.evaluate_fund(fund, None, nav_slice=nav_slice)
    assert result.alert_count == 0


@pytest.mark.asyncio
async def test_severity_escalation(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_drawdown", 0.10, severity="critical", user_id=1)
    await _add_rule(rule_repo, "min_sharpe", 1.0, severity="warning", user_id=1)
    analysis = FundAnalysis(
        fund_id=fund.id, analysis_type="deterministic", period="1y",
        max_drawdown=Decimal("-0.20"), sharpe=Decimal("0.5"),
    )
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 2
    assert result.max_severity == "critical"


@pytest.mark.asyncio
async def test_alert_persisted(engine: RiskEngine, repos, fund: Fund, db_session: AsyncSession) -> None:
    rule_repo, alert_repo = repos
    await _add_rule(rule_repo, "max_drawdown", 0.15, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.20"))
    await engine.evaluate_fund(fund, analysis)
    alerts = await alert_repo.list_by_user(1)
    assert len(alerts) >= 1
    assert alerts[0].alert_type == "max_drawdown"
    assert alerts[0].is_resolved is False


@pytest.mark.asyncio
async def test_global_rule_no_alert_created(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, alert_repo = repos
    await _add_rule(rule_repo, "max_drawdown", 0.15, user_id=None)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.20"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 1
    alerts = await alert_repo.list_by_user(1)
    assert len(alerts) == 0


@pytest.mark.asyncio
async def test_metrics_override_analysis(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_drawdown", 0.15, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.10"))
    metrics = {"max_drawdown": -0.25}
    result = await engine.evaluate_fund(fund, analysis, metrics=metrics)
    assert result.alert_count == 1


@pytest.mark.asyncio
async def test_multiple_rules_untouched(engine: RiskEngine, repos, fund: Fund) -> None:
    rule_repo, _ = repos
    await _add_rule(rule_repo, "max_drawdown", 0.05, user_id=1)
    await _add_rule(rule_repo, "min_sharpe", 2.0, user_id=1)
    analysis = FundAnalysis(fund_id=fund.id, analysis_type="deterministic", period="1y", max_drawdown=Decimal("-0.10"), sharpe=Decimal("1.5"))
    result = await engine.evaluate_fund(fund, analysis)
    assert result.alert_count == 2
