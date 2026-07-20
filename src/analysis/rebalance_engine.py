from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from src.models.portfolio import Portfolio, PortfolioFund
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository

logger = logging.getLogger(__name__)


@dataclass
class RebalanceAction:
    fund_id: int
    fund_code: str
    fund_name: str
    action: str  # buy / sell / hold
    current_weight: Decimal
    target_weight: Decimal
    deviation: Decimal
    estimated_amount: Decimal = Decimal("0")
    reason: str = ""


@dataclass
class RebalanceSuggestion:
    portfolio_id: int
    portfolio_name: str
    actions: list[RebalanceAction] = field(default_factory=list)
    total_buy: Decimal = Decimal("0")
    total_sell: Decimal = Decimal("0")
    total_trades: int = 0
    method: str = "threshold"  # threshold / full

    def to_standard_json(self, total_value: Decimal | None = None) -> dict[str, Any]:
        """Output standard JSON per V1 roadmap:
        target_portfolio [{fund_code, fund_name, target_pct, current_pct, action, estimated_amount}]
        summary {total_buy, total_sell, total_trades, portfolio_value}
        """
        targets: list[dict[str, Any]] = []
        for a in self.actions:
            targets.append({
                "fund_code": a.fund_code,
                "fund_name": a.fund_name,
                "target_pct": round(float(a.target_weight * 100), 2),
                "current_pct": round(float(a.current_weight * 100), 2),
                "deviation_pct": round(float(a.deviation * 100), 2),
                "action": a.action,
                "estimated_amount": float(a.estimated_amount),
                "reason": a.reason,
            })
        return {
            "portfolio_id": self.portfolio_id,
            "portfolio_name": self.portfolio_name,
            "method": self.method,
            "total_trades": self.total_trades,
            "total_buy_amount": float(self.total_buy),
            "total_sell_amount": float(self.total_sell),
            "portfolio_value": float(total_value) if total_value else 0,
            "target_portfolio": targets,
            "summary": self._build_summary_text(),
        }

    def _build_summary_text(self) -> str:
        if self.total_trades == 0:
            return "当前组合配置合理，无需调仓。"
        parts: list[str] = [f"建议进行 {self.total_trades} 笔调仓："]
        for a in self.actions:
            parts.append(f"{'买入' if a.action=='buy' else '卖出'} {a.fund_name}（{a.fund_code}）￥{float(a.estimated_amount):,.2f}")
        parts.append(f"预计买入总额 ￥{float(self.total_buy):,.2f}，卖出总额 ￥{float(self.total_sell):,.2f}")
        return "\n".join(parts)


@dataclass
class PortfolioSnapshot:
    portfolio_id: int
    portfolio_name: str
    total_value: Decimal = Decimal("0")
    total_cost: Decimal = Decimal("0")
    total_return: Decimal = Decimal("0")
    fund_count: int = 0
    allocations: list[dict[str, Any]] = field(default_factory=list)


class RebalanceEngine:
    def __init__(
        self,
        fund_repo: FundRepository,
        nav_repo: NavHistoryRepository,
    ) -> None:
        self._fund_repo = fund_repo
        self._nav_repo = nav_repo

    async def analyze_portfolio(
        self,
        portfolio: Portfolio,
        pfunds: list[PortfolioFund] | None = None,
    ) -> PortfolioSnapshot:
        snapshot = PortfolioSnapshot(
            portfolio_id=portfolio.id,
            portfolio_name=portfolio.name,
        )

        total_value = Decimal("0")
        total_cost = Decimal("0")
        allocs: list[dict[str, Any]] = []

        for pf in (pfunds or []):
            latest_nav = await self._nav_repo.get_latest_nav(pf.fund_id)
            fund = await self._fund_repo.get(pf.fund_id)
            if not latest_nav or not fund:
                continue
            snapshot.fund_count += 1
            allocs.append({
                "fund_id": pf.fund_id,
                "fund_code": fund.code,
                "fund_name": fund.name,
                "target_pct": pf.target_pct,
                "current_pct": pf.current_pct,
                "lower_bound": pf.lower_bound,
                "upper_bound": pf.upper_bound,
                "nav_price": latest_nav.unit_nav,
                "current_value": Decimal("0"),
            })

        snapshot.total_value = total_value
        snapshot.total_cost = total_cost
        snapshot.allocations = allocs
        return snapshot

    async def suggest_rebalance(
        self,
        portfolio: Portfolio,
        pfunds: list[PortfolioFund] | None = None,
        threshold: Decimal = Decimal("0.05"),
        method: str = "threshold",
        total_portfolio_value: Decimal | None = None,
    ) -> RebalanceSuggestion:
        suggestion = RebalanceSuggestion(
            portfolio_id=portfolio.id,
            portfolio_name=portfolio.name,
            method=method,
        )
        if not pfunds:
            return suggestion

        for pf in pfunds:
            action = self._evaluate_fund_allocation(pf, threshold, method)
            if action.action != "hold":
                suggestion.actions.append(action)
                if action.action == "buy":
                    suggestion.total_buy += action.estimated_amount
                else:
                    suggestion.total_sell += action.estimated_amount

        suggestion.total_trades = len(suggestion.actions)

        # compute estimated amounts if total value provided
        if total_portfolio_value and total_portfolio_value > 0:
            for a in suggestion.actions:
                if a.action in ("buy", "sell"):
                    a.estimated_amount = abs(a.deviation) * total_portfolio_value
                else:
                    a.estimated_amount = Decimal("0")
            suggestion.total_buy = sum(
                a.estimated_amount for a in suggestion.actions if a.action == "buy"
            )
            suggestion.total_sell = sum(
                a.estimated_amount for a in suggestion.actions if a.action == "sell"
            )

        logger.info(
            "Rebalance portfolio %s: %d trades, buy=%.2f sell=%.2f",
            portfolio.name, suggestion.total_trades,
            float(suggestion.total_buy), float(suggestion.total_sell),
        )
        return suggestion

    def _evaluate_fund_allocation(
        self,
        pf: PortfolioFund,
        threshold: Decimal,
        method: str,
    ) -> RebalanceAction:
        target = pf.target_pct or Decimal("0")
        current = pf.current_pct or Decimal("0")
        deviation = current - target
        lower = pf.lower_bound
        upper = pf.upper_bound

        fund = pf.fund if hasattr(pf, "fund") and pf.fund else None
        code = fund.code if fund else "unknown"
        name = fund.name if fund else "Unknown"

        if method == "full":
            if abs(deviation) < Decimal("0.0001"):
                return RebalanceAction(pf.fund_id, code, name, "hold", current, target, deviation)
            action_type = "sell" if deviation > 0 else "buy"
            reason = f"Full rebalance: deviation {deviation:.2%}"
            return RebalanceAction(pf.fund_id, code, name, action_type, current, target, deviation, reason=reason)

        if abs(deviation) <= threshold:
            return RebalanceAction(pf.fund_id, code, name, "hold", current, target, deviation)

        if lower is not None and lower > 0 and current < lower:
            return RebalanceAction(
                pf.fund_id, code, name, "buy", current, target, deviation,
                reason=f"Below lower bound {lower:.0%}",
            )
        if upper is not None and upper > 0 and current > upper:
            return RebalanceAction(
                pf.fund_id, code, name, "sell", current, target, deviation,
                reason=f"Above upper bound {upper:.0%}",
            )

        action_type = "sell" if deviation > 0 else "buy"
        reason = f"Deviation {abs(deviation):.2%} exceeds threshold {threshold:.0%}"
        return RebalanceAction(pf.fund_id, code, name, action_type, current, target, deviation, reason=reason)
