from __future__ import annotations

from datetime import datetime
from typing import Any

from src.domain.risk_level import RiskLevel


class FundAnalysisSchema:
    def __init__(
        self,
        fund_code: str,
        score: float,
        trend: str,
        confidence: float,
        risk: str,
        reason: list[str],
        action: str,
        sources: list[str] | None = None,
        timestamp: str | None = None,
    ) -> None:
        self.fund_code = fund_code
        self.score = score
        self.trend = trend
        self.confidence = confidence
        self.risk = risk
        self.reason = reason
        self.action = action
        self.sources = sources or []
        self.timestamp = timestamp or datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "fund_code": self.fund_code,
            "score": self.score,
            "trend": self.trend,
            "confidence": self.confidence,
            "risk": self.risk,
            "reason": self.reason,
            "action": self.action,
            "sources": self.sources,
            "timestamp": self.timestamp,
        }


class PositionSchema:
    def __init__(self, fund_code: str, target_pct: float, action: str = "hold") -> None:
        self.fund_code = fund_code
        self.target_pct = target_pct
        self.action = action

    def to_dict(self) -> dict[str, Any]:
        return {"fund_code": self.fund_code, "target_pct": self.target_pct, "action": self.action}


class PortfolioSchema:
    def __init__(
        self,
        cash_pct: float,
        positions: list[PositionSchema],
        rebalance: list[dict[str, Any]] | None = None,
    ) -> None:
        self.cash_pct = cash_pct
        self.positions = positions
        self.rebalance = rebalance or []

    def to_dict(self) -> dict[str, Any]:
        return {
            "cash": self.cash_pct,
            "positions": [p.to_dict() for p in self.positions],
            "rebalance": self.rebalance,
        }


class RebalanceSchema:
    def __init__(
        self,
        proposed_allocation: list[dict[str, Any]],
        trade_plan: list[dict[str, Any]],
        estimated_cost: float = 0.0,
        expected_improvement: str = "",
    ) -> None:
        self.proposed_allocation = proposed_allocation
        self.trade_plan = trade_plan
        self.estimated_cost = estimated_cost
        self.expected_improvement = expected_improvement

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposed_allocation": self.proposed_allocation,
            "trade_plan": self.trade_plan,
            "estimated_cost": self.estimated_cost,
            "expected_improvement": self.expected_improvement,
        }


class AIOutputSchema:
    def __init__(
        self,
        content: Any,
        risk_level: RiskLevel = RiskLevel.LOW,
        confidence: float = 1.0,
        reason: str = "",
        sources: list[str] | None = None,
    ) -> None:
        self.content = content
        self.risk_level = risk_level
        self.confidence = confidence
        self.reason = reason
        self.sources = sources or []
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "content": self.content,
            "risk_level": self.risk_level.value,
            "confidence": self.confidence,
            "reason": self.reason,
            "sources": self.sources,
            "timestamp": self.timestamp,
        }
