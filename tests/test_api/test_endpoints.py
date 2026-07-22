from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.analysis.engine import AnalysisEngine
from src.analysis.rebalance_engine import RebalanceAction, RebalanceEngine, RebalanceSuggestion
from src.analysis.report_generator import ReportGenerator
from src.analysis.risk_engine import RiskEngine
from src.data.coordinator import DataCoordinator
from src.main import app
from src.services.analysis_service import AnalysisService
from src.services.fund_service import FundService
from src.services.portfolio_service import PortfolioService
from src.services.report_service import ReportService
from src.services.risk_service import RiskService
from src.services.user_service import UserService
from src.trading.engine import PortfolioSummary, TradingEngine


@pytest.fixture(autouse=True)
def override_deps():
    fund_svc = AsyncMock(spec=FundService)
    fund_svc.get_fund_by_code.return_value = None
    fund_svc.list_funds.return_value = []
    fund_svc.search_funds.return_value = []

    port_svc = AsyncMock(spec=PortfolioService)
    port_svc.list_user_portfolios.return_value = []
    port_svc.get_portfolio.return_value = None
    port_svc.get_portfolio_funds.return_value = []

    class FakeObj:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    port_svc.create_portfolio.return_value = FakeObj(id=1, name="Test", user_id=1, is_active=True)

    analysis_svc = AsyncMock(spec=AnalysisService)
    analysis_svc.get_market_analysis.return_value = None
    analysis_svc.get_macro_analysis.return_value = None
    analysis_svc.get_fund_analysis.return_value = None

    report_svc = AsyncMock(spec=ReportService)
    report_svc.list_user_reports.return_value = []
    report_svc.get_report.return_value = None
    report_svc.get_latest_report.return_value = None

    risk_svc = AsyncMock(spec=RiskService)
    risk_svc.get_rules.return_value = []
    risk_svc.get_user_alerts.return_value = []
    risk_svc.get_unresolved_alerts.return_value = []
    risk_svc.create_rule.return_value = FakeObj(id=1, name="R1", rule_type="max_drawdown", severity="warning", params='{"threshold": 0.0}')
    risk_svc.delete_rule.return_value = True
    risk_svc.resolve_alert.return_value = True

    user_svc = AsyncMock(spec=UserService)

    _registered_user = FakeObj(
        id=1, username="t", email="t@t.com", hashed_password="$sha256$148de9c5a7a44d19e56cd9ae1a554bf67847afb0c58f6e12fa29ac7ddfca9940",
    )

    async def _get_by_username(uname):
        return _registered_user if uname == "t" else None

    user_svc.get_by_username.side_effect = _get_by_username
    user_svc.get_by_email.return_value = None
    user_svc.create_user.return_value = FakeObj(id=1, username="test", email="test@test.com", is_active=True)
    user_svc.get_user.return_value = FakeObj(id=1, username="test")

    risk_engine = AsyncMock(spec=RiskEngine)
    rebalance_engine = AsyncMock(spec=RebalanceEngine)
    rebalance_engine.suggest_rebalance.return_value = RebalanceSuggestion(portfolio_id=1, portfolio_name="Test")

    class FakeReport:
        id = 1
        title = "Daily Report"
        report_type = "daily"
        content_markdown = ""
        summary = ""
        market_review = ""
        fund_analysis = ""
        portfolio_analysis = ""
        risk_analysis = ""
        suggestions = ""
        is_generated = True
        generated_at = "2026-07-20T00:00:00"

    report_gen = AsyncMock(spec=ReportGenerator)
    report_gen.generate_daily_report.return_value = FakeReport()
    report_gen.generate_weekly_report.return_value = FakeReport()
    report_gen.generate_monthly_report.return_value = FakeReport()

    analysis_engine = AsyncMock(spec=AnalysisEngine)

    class FakeResult:
        total = 10
        success = 8
        failed = 2

    coordinator = AsyncMock(spec=DataCoordinator)
    coordinator.collect_all_funds.return_value = FakeResult()
    coordinator.collect_all_navs.return_value = [FakeResult()]
    coordinator.collect_all_indices.return_value = FakeResult()

    trading_engine = AsyncMock(spec=TradingEngine)

    class FakeAccount:
        user_id = 1
        cash_balance = 900000.0
        initial_capital = 1000000.0
        total_value = 950000.0
        total_return = -50000.0
        return_pct = -5.0

    class FakePortfolioSummary:
        account = FakeAccount()
        positions = []
        position_count = 0

    trading_engine.get_portfolio_summary.return_value = FakePortfolioSummary()
    trading_engine.get_positions.return_value = []
    trading_engine._order_repo = AsyncMock()
    trading_engine._order_repo.list_by_user.return_value = []
    trading_engine.place_order.return_value = FakeObj(success=True, status="filled")
    trading_engine.cancel_order.return_value = True

    manual_broker = AsyncMock()
    manual_broker.get_pending_instructions.return_value = []
    manual_broker.save_daily_instructions.return_value = []
    manual_broker.mark_instruction.return_value = True
    manual_broker.place_order.return_value = {"success": True, "status": "filled", "order_id": 1}

    performance_tracker = AsyncMock()
    performance_tracker.track_portfolio_snapshot.return_value = {
        "user_id": 1, "total_value": 950000, "cash_balance": 900000,
        "total_return": -50000, "return_pct": -5.0, "position_count": 0,
    }

    parameter_optimizer = AsyncMock()
    parameter_optimizer.optimize_rebalance_threshold.return_value = type("Result", (), {
        "suggested_threshold": 0.08, "market_regime": "neutral",
        "confidence": 0.7, "reason": "test",
    })()

    suggestion_engine = AsyncMock()
    suggestion_engine.generate_suggestions.return_value = [
        {"category": "risk", "title": "Test", "description": "desc",
         "priority": "high", "action": "do something", "created_at": "2026-01-01"},
    ]

    nav_repo = AsyncMock()
    nav_repo.get_latest_nav.return_value = None
    nav_repo.list_by_date_range.return_value = []

    deps = {
        "get_fund_service": lambda: fund_svc,
        "get_portfolio_service": lambda: port_svc,
        "get_analysis_service": lambda: analysis_svc,
        "get_report_service": lambda: report_svc,
        "get_risk_service": lambda: risk_svc,
        "get_user_service": lambda: user_svc,
        "get_risk_engine": lambda: risk_engine,
        "get_rebalance_engine": lambda: rebalance_engine,
        "get_report_generator": lambda: report_gen,
        "get_analysis_engine": lambda: analysis_engine,
        "get_data_coordinator": lambda: coordinator,
        "get_cache": lambda: None,
        "get_trading_engine": lambda: trading_engine,
        "get_manual_broker": lambda: manual_broker,
        "get_performance_tracker": lambda: performance_tracker,
        "get_parameter_optimizer": lambda: parameter_optimizer,
        "get_suggestion_engine": lambda: suggestion_engine,
        "get_nav_repo": lambda: nav_repo,
    }

    from src.api.v1 import dependencies as deps_module

    overrides = {}
    for name, factory in deps.items():
        fn = getattr(deps_module, name, None)
        if fn:
            overrides[fn] = factory

    app.dependency_overrides.update(overrides)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient) -> None:
    response = await client.get("/api/v1/system/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_root(client: AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 200
    assert "name" in response.json()


@pytest.mark.asyncio
async def test_list_funds(client: AsyncClient) -> None:
    response = await client.get("/api/v1/funds")
    assert response.status_code == 200
    assert "data" in response.json()


@pytest.mark.asyncio
async def test_get_fund_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/funds/NONEXIST")
    assert response.status_code == 200
    assert response.json()["data"] is None


@pytest.mark.asyncio
async def test_auth_register(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/register", json={"username": "newuser", "email": "new@test.com", "password": "secret123"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_auth_login(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/login", json={"username": "t", "password": "p"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_create_portfolio(client: AsyncClient) -> None:
    response = await client.post("/api/v1/portfolios", json={"name": "Test"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_portfolio_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/portfolios/999")
    assert response.status_code == 200
    data = response.json()
    assert data["data"] is None


@pytest.mark.asyncio
async def test_list_portfolios(client: AsyncClient) -> None:
    response = await client.get("/api/v1/portfolios")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_portfolio_rebalance(client: AsyncClient) -> None:
    response = await client.post("/api/v1/portfolios/1/rebalance", json={"threshold": 0.05})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_portfolio_analyze(client: AsyncClient) -> None:
    response = await client.post("/api/v1/portfolios/1/analyze", json={"period": "1y"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_risk_rules(client: AsyncClient) -> None:
    response = await client.get("/api/v1/risk/rules")
    assert response.status_code == 200
    assert "data" in response.json()


@pytest.mark.asyncio
async def test_risk_alerts(client: AsyncClient) -> None:
    response = await client.get("/api/v1/risk/alerts")
    assert response.status_code == 200
    assert "data" in response.json()


@pytest.mark.asyncio
async def test_create_risk_rule(client: AsyncClient) -> None:
    response = await client.post("/api/v1/risk/rules", json={"name": "R1", "rule_type": "max_drawdown"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_list_reports(client: AsyncClient) -> None:
    response = await client.get("/api/v1/reports")
    assert response.status_code == 200
    assert "data" in response.json()


@pytest.mark.asyncio
async def test_get_report(client: AsyncClient) -> None:
    response = await client.get("/api/v1/reports/1")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_generate_daily_report(client: AsyncClient) -> None:
    response = await client.post("/api/v1/reports/generate?report_type=daily")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_generate_weekly_report(client: AsyncClient) -> None:
    response = await client.post("/api/v1/reports/generate?report_type=weekly")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_generate_monthly_report(client: AsyncClient) -> None:
    response = await client.post("/api/v1/reports/generate?report_type=monthly")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_market_analysis(client: AsyncClient) -> None:
    response = await client.get("/api/v1/analysis/market")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_macro_analysis(client: AsyncClient) -> None:
    response = await client.get("/api/v1/analysis/macro")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_collect_data(client: AsyncClient) -> None:
    response = await client.post("/api/v1/system/data/collect", json={"item_type": "funds"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_collect_navs(client: AsyncClient) -> None:
    response = await client.post("/api/v1/system/data/collect", json={"item_type": "navs"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_collect_indices(client: AsyncClient) -> None:
    response = await client.post("/api/v1/system/data/collect", json={"item_type": "indices"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_collect_unknown(client: AsyncClient) -> None:
    response = await client.post("/api/v1/system/data/collect", json={"item_type": "unknown"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_delete_risk_rule(client: AsyncClient) -> None:
    response = await client.delete("/api/v1/risk/rules/1")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_resolve_alert(client: AsyncClient) -> None:
    response = await client.post("/api/v1/risk/alerts/1/resolve")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_get_latest_report(client: AsyncClient) -> None:
    response = await client.get("/api/v1/reports/latest/daily")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_add_fund_to_portfolio(client: AsyncClient) -> None:
    response = await client.post("/api/v1/portfolios/1/funds", json={"fund_code": "110011", "target_pct": 0.5})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_unresolved_alerts(client: AsyncClient) -> None:
    response = await client.get("/api/v1/risk/alerts?unresolved=true")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_search_funds(client: AsyncClient) -> None:
    response = await client.get("/api/v1/funds?keyword=test")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_dashboard_html(client: AsyncClient) -> None:
    response = await client.get("/api/v1/dashboard")
    assert response.status_code == 200
    html = response.text
    assert "FundPilot" in html
    assert "dashboard" in html.lower()
    assert "bootstrap" in html.lower()
    assert "chart" in html.lower()


@pytest.mark.asyncio
async def test_trading_account(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/account")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_trading_positions(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/positions")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_trading_orders(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/orders")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_trading_place_order(client: AsyncClient) -> None:
    response = await client.post("/api/v1/trading/orders", json={
        "fund_id": 1, "direction": "buy", "shares": 100,
    })
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_trading_cancel_order(client: AsyncClient) -> None:
    response = await client.post("/api/v1/trading/orders/1/cancel")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_trading_summary(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/summary")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_broker_list_instructions(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/manual/instructions")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_broker_generate_instructions(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/manual/generate")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_broker_mark_instruction(client: AsyncClient) -> None:
    response = await client.post("/api/v1/trading/manual/instructions/1", json={"status": "executed"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_broker_place_order(client: AsyncClient) -> None:
    response = await client.post("/api/v1/trading/manual/orders?fund_id=1&direction=buy&shares=100")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_broker_report(client: AsyncClient) -> None:
    response = await client.get("/api/v1/trading/manual/report")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_learning_metrics(client: AsyncClient) -> None:
    response = await client.get("/api/v1/learning/metrics")
    assert response.status_code == 200
    assert "data" in response.json()


@pytest.mark.asyncio
async def test_learning_optimize(client: AsyncClient) -> None:
    response = await client.get("/api/v1/learning/optimize?threshold=0.05")
    assert response.status_code == 200
    data = response.json()["data"]
    assert "suggested_threshold" in data


@pytest.mark.asyncio
async def test_learning_suggestions(client: AsyncClient) -> None:
    response = await client.get("/api/v1/learning/suggestions")
    assert response.status_code == 200

