from __future__ import annotations

from src.domain.risk_level import RiskLevel
from src.domain.schemas import AIOutputSchema, FundAnalysisSchema, PortfolioSchema, PositionSchema
from src.domain.task_state import TaskStatus


def test_risk_level_values() -> None:
    assert RiskLevel.LOW.value == "low"
    assert RiskLevel.MEDIUM.value == "medium"
    assert RiskLevel.HIGH.value == "high"
    assert RiskLevel.CRITICAL.value == "critical"


def test_fund_analysis_schema() -> None:
    schema = FundAnalysisSchema(
        fund_code="110011",
        score=91,
        trend="bullish",
        confidence=0.91,
        risk="medium",
        reason=["strong performance", "good management"],
        action="hold",
    )
    d = schema.to_dict()
    assert d["fund_code"] == "110011"
    assert d["score"] == 91
    assert d["trend"] == "bullish"
    assert d["confidence"] == 0.91
    assert d["action"] == "hold"
    assert len(d["reason"]) == 2


def test_portfolio_schema() -> None:
    position = PositionSchema(fund_code="110011", target_pct=30)
    schema = PortfolioSchema(cash_pct=20, positions=[position])
    d = schema.to_dict()
    assert d["cash"] == 20
    assert len(d["positions"]) == 1
    assert d["positions"][0]["fund_code"] == "110011"


def test_ai_output_schema() -> None:
    schema = AIOutputSchema(
        content={"result": "ok"},
        risk_level=RiskLevel.HIGH,
        confidence=0.75,
        reason="market volatility",
    )
    d = schema.to_dict()
    assert d["risk_level"] == "high"
    assert d["confidence"] == 0.75
    assert d["reason"] == "market volatility"
    assert "timestamp" in d


def test_task_status_values() -> None:
    assert TaskStatus.PENDING.value == "pending"
    assert TaskStatus.RUNNING.value == "running"
    assert TaskStatus.COMPLETED.value == "completed"
    assert TaskStatus.FAILED.value == "failed"
