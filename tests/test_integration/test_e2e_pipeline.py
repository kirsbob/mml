"""
End-to-end integration tests for FundPilot AI core pipeline.

Covers: data seeding → pipeline run → risk alerts → advice stats → report generation.
Uses the live server (must be running on localhost:8000).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from decimal import Decimal

import pytest
import httpx

BASE_URL = os.environ.get("FUNDPILOT_TEST_URL", "http://127.0.0.1:8000")
API = f"{BASE_URL}/api/v1"


@pytest.fixture
async def client():
    async with httpx.AsyncClient(timeout=120.0) as c:
        yield c


@pytest.mark.integration
class TestHealthAndConfig:
    async def test_health_check(self, client: httpx.AsyncClient):
        r = await client.get(f"{API}/system/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert "version" in data

    async def test_config_readable(self, client: httpx.AsyncClient):
        r = await client.get(f"{API}/system/config")
        assert r.status_code == 200
        data = r.json()
        assert "version" in data
        assert "ai_provider" in data
        assert "scheduler_enabled" in data
        assert "auth_require_token" in data


@pytest.mark.integration
class TestPipeline:
    async def test_run_pipeline_succeeds(self, client: httpx.AsyncClient):
        """The full pipeline should complete with all expected step keys."""
        r = await client.post(
            f"{API}/system/run-pipeline",
            json={"collect_navs": False, "send_email": False},
        )
        assert r.status_code == 200
        data = r.json()
        result = data.get("data", {})
        steps = result.get("steps", {})

        required_steps = [
            "collect", "portfolio", "position", "analyze",
            "optimization", "suggestions", "agents", "ai_summary",
        ]
        for step in required_steps:
            assert step in steps, f"Missing step: {step}"

        assert result.get("duration_sec", 0) > 0, "Pipeline should take some time"

    async def test_agents_produce_output(self, client: httpx.AsyncClient):
        """Each key agent should produce non-empty output."""
        r = await client.post(
            f"{API}/system/run-pipeline",
            json={"collect_navs": False, "send_email": False},
        )
        assert r.status_code == 200
        agents = r.json()["data"]["steps"]["agents"]
        assert agents.get("success") is True

        results = agents.get("results", {})
        key_agents = ["market", "fund", "risk", "strategy", "portfolio"]
        for name in key_agents:
            output = results.get(name, "")
            assert len(output) > 0, f"Agent '{name}' produced empty output"

    async def test_ai_summary_non_empty(self, client: httpx.AsyncClient):
        """AI summary should contain meaningful content (at least 50 chars)."""
        r = await client.post(
            f"{API}/system/run-pipeline",
            json={"collect_navs": False, "send_email": False},
        )
        assert r.status_code == 200
        summary = r.json()["data"]["steps"].get("ai_summary", "")
        assert len(summary) >= 50, f"AI summary too short: {len(summary)} chars"

    async def test_macro_data_collected(self, client: httpx.AsyncClient):
        """Macro data should have at least some values (not all None)."""
        r = await client.post(
            f"{API}/system/run-pipeline",
            json={"collect_navs": False, "send_email": False},
        )
        assert r.status_code == 200
        macro = r.json()["data"]["steps"].get("macro", {})
        non_null = sum(1 for v in macro.values() if v is not None and v != 0)
        assert non_null >= 1, f"Macro data all null: {macro}"


@pytest.mark.integration
class TestRiskAlerts:
    async def test_alerts_endpoint_accessible(self, client: httpx.AsyncClient):
        """Risk alerts endpoint should return a list (empty or not)."""
        r = await client.get(f"{API}/risk/alerts?unresolved=true")
        assert r.status_code == 200
        data = r.json()
        assert "data" in data
        assert isinstance(data["data"], list)

    async def test_manager_change_detection_ran(self, client: httpx.AsyncClient):
        """Pipeline should have checked manager changes."""
        r = await client.post(
            f"{API}/system/run-pipeline",
            json={"collect_navs": False, "send_email": False},
        )
        assert r.status_code == 200
        mgr = r.json()["data"]["steps"].get("manager_changes", {})
        assert "checked" in mgr, "manager_changes step missing"
        assert mgr["checked"] >= 0, "checked count should be >= 0"


@pytest.mark.integration
class TestAdviceStats:
    async def test_stats_structure_even_when_zero(self, client: httpx.AsyncClient):
        """Advice stats should have correct structure even with 0 records."""
        r = await client.get(f"{API}/learning/advice-stats?days=90")
        assert r.status_code == 200
        data = r.json()["data"]
        required_keys = [
            "total_advice", "executed_count", "skipped_count",
            "correct_count", "incorrect_count", "neutral_count",
            "overall_accuracy", "executed", "skipped",
        ]
        for key in required_keys:
            assert key in data, f"Missing key in advice stats: {key}"

        for sub in ("executed", "skipped"):
            sub_data = data[sub]
            for sk in ("count", "correct", "incorrect", "accuracy"):
                assert sk in sub_data, f"Missing {sub}.{sk}"

    async def test_decision_log_accessible(self, client: httpx.AsyncClient):
        """Decision log should return entries list (even if empty)."""
        r = await client.get(f"{API}/learning/decision-log?days=90&limit=10")
        assert r.status_code == 200
        data = r.json()
        assert "entries" in data
        assert isinstance(data["entries"], list)


@pytest.mark.integration
class TestReports:
    async def test_generate_and_download_report(self, client: httpx.AsyncClient):
        """Generate a daily report and verify it can be downloaded."""
        r = await client.post(
            f"{API}/reports/generate",
            params={"report_type": "daily", "user_id": 1, "portfolio_id": 1},
        )
        assert r.status_code == 200

        r2 = await client.get(f"{API}/reports")
        assert r2.status_code == 200
        reports = r2.json().get("data", [])
        assert len(reports) > 0, "No reports found after generation"

        report_id = reports[0].get("id")
        if report_id:
            r3 = await client.get(f"{API}/reports/{report_id}")
            assert r3.status_code == 200
            detail = r3.json().get("data", {})
            assert detail is not None


@pytest.mark.integration
class TestTrading:
    async def test_account_and_positions(self, client: httpx.AsyncClient):
        """Account and positions endpoints should return data."""
        r = await client.get(f"{API}/trading/account?user_id=1")
        assert r.status_code == 200
        acc = r.json().get("data", {})
        assert "cash_balance" in acc or "total_value" in acc

        r2 = await client.get(f"{API}/trading/positions?user_id=1")
        assert r2.status_code == 200
        assert isinstance(r2.json().get("data"), list)

    async def test_rebalance_api(self, client: httpx.AsyncClient):
        """Rebalance endpoint should accept valid weights."""
        positions_r = await client.get(f"{API}/trading/positions?user_id=1")
        positions = positions_r.json().get("data", [])
        if len(positions) < 2:
            pytest.skip("Need at least 2 positions for rebalance test")

        weights = {p["fund_id"]: 1.0 / len(positions) for p in positions}
        r = await client.post(
            f"{API}/trading/rebalance",
            params={"user_id": 1},
            json={"target_weights": weights},
        )
        assert r.status_code == 200
        result = r.json().get("data", {})
        assert "total_orders" in result
        assert "message" in result


@pytest.mark.integration
class TestBacktest:
    async def test_backtest_single_strategy(self, client: httpx.AsyncClient):
        """Backtest with equal weights should return valid result."""
        r = await client.post(
            f"{API}/system/backtest",
            json={
                "fund_ids": [1, 2, 3, 4, 5],
                "weights": [0.2, 0.2, 0.2, 0.2, 0.2],
                "initial_capital": 100000,
                "rebalance_days": 90,
            },
        )
        assert r.status_code == 200
        result = r.json().get("data", {})
        assert "total_return" in result
        assert "sharpe" in result
        assert "max_drawdown_pct" in result

    async def test_backtest_compare_strategies(self, client: httpx.AsyncClient):
        """Multi-strategy backtest should return comparison data."""
        r = await client.post(
            f"{API}/system/backtest/compare",
            json={
                "fund_ids": [1, 2, 3, 4, 5],
                "initial_capital": 100000,
            },
        )
        assert r.status_code == 200
        data = r.json().get("data", {})
        comparison = r.json().get("comparison", {})
        assert len(data) >= 1, "Should have at least 1 strategy result"
        assert len(comparison) == len(data)


@pytest.mark.integration
class TestAuth:
    async def test_register_and_login(self, client: httpx.AsyncClient):
        """Register a new user and login."""
        import secrets
        uname = f"e2e_{secrets.token_hex(4)}"
        r = await client.post(
            f"{API}/auth/register",
            json={"username": uname, "email": f"{uname}@test.com", "password": "test1234"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["token_type"] == "bearer"
        assert data["user_id"] > 0
        assert len(data["access_token"]) > 10

        token = data["access_token"]
        r2 = await client.get(
            f"{API}/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 200

    async def test_forgot_password_flow(self, client: httpx.AsyncClient):
        """Forgot password -> reset password flow."""
        r1 = await client.post(
            f"{API}/auth/forgot-password",
            json={"email": "demo@fundpilot.ai"},
        )
        assert r1.status_code == 200, f"forgot-password failed: {r1.status_code} {r1.text[:300]}"
        token = r1.json().get("reset_token")
        assert token is not None
        assert len(token) > 20
