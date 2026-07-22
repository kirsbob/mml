from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.trading.models import SimulatedAccount, SimulatedOrder, SimulatedPosition
from src.trading.repositories import (
    SimulatedAccountRepository,
    SimulatedOrderRepository,
    SimulatedPositionRepository,
)

logger = logging.getLogger(__name__)

COMMISSION_RATE = Decimal("0.001")  # 0.1%


@dataclass
class OrderResult:
    order_id: int
    success: bool
    status: str
    message: str = ""
    filled_shares: Decimal = Decimal("0")
    price: Decimal | None = None
    total_amount: Decimal = Decimal("0")


@dataclass
class PortfolioSummary:
    account: dict[str, Any] = field(default_factory=dict)
    positions: list[dict[str, Any]] = field(default_factory=list)
    total_value: Decimal = Decimal("0")
    total_return: Decimal = Decimal("0")
    return_pct: Decimal = Decimal("0")
    position_count: int = 0


class TradingEngine:
    def __init__(
        self,
        account_repo: SimulatedAccountRepository,
        position_repo: SimulatedPositionRepository,
        order_repo: SimulatedOrderRepository,
        nav_repo: NavHistoryRepository,
        fund_repo: FundRepository | None = None,
    ) -> None:
        self._account_repo = account_repo
        self._position_repo = position_repo
        self._order_repo = order_repo
        self._nav_repo = nav_repo
        self._fund_repo = fund_repo

    async def get_or_create_account(self, user_id: int) -> SimulatedAccount:
        acc = await self._account_repo.get_by_user(user_id)
        if not acc:
            acc = SimulatedAccount(user_id=user_id)
            acc = await self._account_repo.add(acc)
        return acc

    async def place_order(
        self,
        user_id: int,
        fund_id: int,
        direction: str,
        shares: Decimal,
        order_type: str = "market",
        limit_price: Decimal | None = None,
    ) -> OrderResult:
        if direction not in ("buy", "sell"):
            return OrderResult(0, False, "rejected", message=f"Invalid direction: {direction}")

        if shares <= Decimal("0"):
            return OrderResult(0, False, "rejected", message="Shares must be positive")

        if order_type not in ("market", "limit"):
            return OrderResult(0, False, "rejected", message=f"Invalid order type: {order_type}")

        account = await self.get_or_create_account(user_id)

        price: Decimal | None = None
        if order_type == "limit":
            price = limit_price
            if price is None or price <= Decimal("0"):
                return OrderResult(0, False, "rejected", message="Limit price must be provided and positive")
            if direction == "buy":
                total = (shares * price).quantize(Decimal("0.0001"))
                commission = (total * COMMISSION_RATE).quantize(Decimal("0.0001"))
                needed = total + commission
                if needed > account.cash_balance:
                    return OrderResult(0, False, "rejected", message=f"Insufficient cash: need {needed}, have {account.cash_balance}")
            else:  # sell
                pos = await self._position_repo.get_by_user_and_fund(user_id, fund_id)
                if not pos or pos.shares < shares:
                    return OrderResult(0, False, "rejected", message=f"Insufficient shares: need {shares}, have {pos.shares if pos else 0}")
            order = SimulatedOrder(
                user_id=user_id, fund_id=fund_id, order_type=order_type,
                direction=direction, requested_shares=shares, filled_shares=Decimal("0"),
                price=None, limit_price=price, status="pending", total_amount=Decimal("0"), commission=Decimal("0"),
            )
            order = await self._order_repo.add(order)
            return OrderResult(order.id, True, "pending", filled_shares=Decimal("0"))

        if direction == "buy":
            price = limit_price or await self._get_market_price(fund_id)
            if price is None or price <= Decimal("0"):
                return OrderResult(0, False, "rejected", message="Cannot determine price")
            total = (shares * price).quantize(Decimal("0.0001"))
            commission = (total * COMMISSION_RATE).quantize(Decimal("0.0001"))
            needed = total + commission
            if needed > account.cash_balance:
                return OrderResult(0, False, "rejected", message=f"Insufficient cash: need {needed}, have {account.cash_balance}")
            account.cash_balance -= needed
            await self._account_repo.update(account)
            pos = await self._position_repo.get_by_user_and_fund(user_id, fund_id)
            total_cost_with_commission = total + commission
            if not pos:
                pos = SimulatedPosition(user_id=user_id, fund_id=fund_id, shares=shares, avg_cost=price, total_cost=total_cost_with_commission)
            else:
                new_shares = pos.shares + shares
                if new_shares > Decimal("0"):
                    pos.avg_cost = ((pos.avg_cost or Decimal("0")) * pos.shares + price * shares) / new_shares
                pos.shares = new_shares
                pos.total_cost = (pos.total_cost or Decimal("0")) + total_cost_with_commission
            await self._position_repo.add(pos) if not pos.id else await self._position_repo.update(pos)
        else:  # sell
            pos = await self._position_repo.get_by_user_and_fund(user_id, fund_id)
            if not pos or pos.shares < shares:
                return OrderResult(0, False, "rejected", message=f"Insufficient shares: need {shares}, have {pos.shares if pos else 0}")
            price = limit_price or await self._get_market_price(fund_id)
            if price is None or price <= Decimal("0"):
                return OrderResult(0, False, "rejected", message="Cannot determine price")
            total = (shares * price).quantize(Decimal("0.0001"))
            commission = (total * COMMISSION_RATE).quantize(Decimal("0.0001"))
            proceeds = total - commission
            cost_per_share = (pos.total_cost or Decimal("0")) / pos.shares if pos.shares > Decimal("0") else Decimal("0")
            cost_of_sold = shares * cost_per_share
            realized_pnl = proceeds - cost_of_sold
            account.cash_balance += proceeds
            await self._account_repo.update(account)
            pos.shares -= shares
            pos.total_cost = max(Decimal("0"), (pos.total_cost or Decimal("0")) - cost_of_sold)
            if pos.shares > Decimal("0"):
                pos.avg_cost = (pos.total_cost / pos.shares).quantize(Decimal("0.0001"))
            pos.total_return = (pos.total_return or Decimal("0")) + realized_pnl
            if pos.shares <= Decimal("0"):
                await self._position_repo.delete(pos.id)
            else:
                await self._position_repo.update(pos)

        order = SimulatedOrder(
            user_id=user_id, fund_id=fund_id, order_type=order_type,
            direction=direction, requested_shares=shares, filled_shares=shares,
            price=price, status="filled", total_amount=total, commission=commission,
        )
        order = await self._order_repo.add(order)
        await self._update_account_summary(user_id)
        logger.info("Order %s: %s %s shares of fund %d at %s", order.id, direction, shares, fund_id, price)
        return OrderResult(order.id, True, "filled", filled_shares=shares, price=price, total_amount=total)

    async def match_pending_orders(self, user_id: int | None = None) -> list[int]:
        filled_ids: list[int] = []
        orders = await self._order_repo.list_pending()
        if user_id:
            orders = [o for o in orders if o.user_id == user_id]
        for order in orders:
            nav = await self._nav_repo.get_latest_nav(order.fund_id)
            if not nav or not nav.unit_nav:
                continue
            market_price = nav.unit_nav
            should_fill = False
            if order.direction == "buy" and order.limit_price and market_price <= order.limit_price:
                should_fill = True
            elif order.direction == "sell" and order.limit_price and market_price >= order.limit_price:
                should_fill = True
            if not should_fill:
                continue
            account = await self.get_or_create_account(order.user_id)
            shares = order.requested_shares
            price = market_price
            total = (shares * price).quantize(Decimal("0.0001"))
            commission = (total * COMMISSION_RATE).quantize(Decimal("0.0001"))
            if order.direction == "buy":
                needed = total + commission
                if needed > account.cash_balance:
                    continue
                account.cash_balance -= needed
                await self._account_repo.update(account)
                pos = await self._position_repo.get_by_user_and_fund(order.user_id, order.fund_id)
                total_cost_with_commission = total + commission
                if not pos:
                    pos = SimulatedPosition(user_id=order.user_id, fund_id=order.fund_id, shares=shares, avg_cost=price, total_cost=total_cost_with_commission)
                else:
                    new_shares = pos.shares + shares
                    if new_shares > Decimal("0"):
                        pos.avg_cost = ((pos.avg_cost or Decimal("0")) * pos.shares + price * shares) / new_shares
                    pos.shares = new_shares
                    pos.total_cost = (pos.total_cost or Decimal("0")) + total_cost_with_commission
                await self._position_repo.add(pos) if not pos.id else await self._position_repo.update(pos)
            else:
                pos = await self._position_repo.get_by_user_and_fund(order.user_id, order.fund_id)
                if not pos or pos.shares < shares:
                    continue
                proceeds = total - commission
                cost_per_share = (pos.total_cost or Decimal("0")) / pos.shares if pos.shares > Decimal("0") else Decimal("0")
                cost_of_sold = shares * cost_per_share
                realized_pnl = proceeds - cost_of_sold
                account.cash_balance += proceeds
                await self._account_repo.update(account)
                pos.shares -= shares
                pos.total_cost = max(Decimal("0"), (pos.total_cost or Decimal("0")) - cost_of_sold)
                if pos.shares > Decimal("0"):
                    pos.avg_cost = (pos.total_cost / pos.shares).quantize(Decimal("0.0001"))
                pos.total_return = (pos.total_return or Decimal("0")) + realized_pnl
                if pos.shares <= Decimal("0"):
                    await self._position_repo.delete(pos.id)
                else:
                    await self._position_repo.update(pos)

            order.price = price
            order.filled_shares = shares
            order.total_amount = total
            order.commission = commission
            order.status = "filled"
            await self._order_repo.update(order)
            await self._update_account_summary(order.user_id)
            filled_ids.append(order.id)
        return filled_ids

    async def cancel_order(self, order_id: int, user_id: int) -> bool:
        order = await self._order_repo.get(order_id)
        if not order or order.user_id != user_id:
            return False
        if order.status not in ("pending",):
            return False
        await self._order_repo.update_fields(order_id, status="cancelled")
        return True

    async def get_positions(self, user_id: int) -> list[dict[str, Any]]:
        positions = await self._position_repo.list_by_user(user_id)
        result = []
        for p in positions:
            fund = await self._fund_repo.get(p.fund_id) if self._fund_repo else None
            nav = await self._nav_repo.get_latest_nav(p.fund_id)
            current_price = nav.unit_nav if nav else p.avg_cost
            current_value = (p.shares * current_price).quantize(Decimal("0.0001"))
            total_return = current_value - (p.total_cost or Decimal("0"))
            return_pct = (total_return / (p.total_cost or Decimal("1"))) * Decimal("100") if p.total_cost and p.total_cost > Decimal("0") else Decimal("0")
            daily_ret = nav.daily_return if nav and nav.daily_return else Decimal("0")
            ret_factor = daily_ret / Decimal("100")
            today_change = (current_value * ret_factor / (Decimal("1") + ret_factor)).quantize(Decimal("0.01"))
            today_change_pct = daily_ret

            result.append({
                "fund_id": p.fund_id,
                "fund_code": fund.code if fund else "",
                "fund_name": fund.name if fund else "",
                "shares": float(p.shares),
                "avg_cost": float(p.avg_cost) if p.avg_cost else None,
                "total_cost": float(p.total_cost) if p.total_cost else None,
                "current_price": float(current_price),
                "current_value": float(current_value),
                "total_return": float(total_return),
                "return_pct": float(return_pct),
                "today_change": float(today_change),
                "today_change_pct": float(today_change_pct),
                "nav_date": str(nav.nav_date) if nav and hasattr(nav, 'nav_date') else "",
                "nav_type": nav.nav_type if nav else "official",
            })
        return result

    async def get_portfolio_summary(self, user_id: int) -> PortfolioSummary:
        account = await self.get_or_create_account(user_id)
        positions = await self.get_positions(user_id)
        positions_value = sum(p["current_value"] for p in positions)
        total_value = float(account.cash_balance) + positions_value
        total_return = total_value - float(account.initial_capital)
        return_pct = (Decimal(str(total_return)) / account.initial_capital) * Decimal("100") if float(account.initial_capital) > 0 else Decimal("0")
        return PortfolioSummary(
            account={
                "user_id": account.user_id,
                "cash_balance": float(account.cash_balance),
                "initial_capital": float(account.initial_capital),
                "total_value": total_value,
                "total_return": total_return,
                "return_pct": float(return_pct),
                "position_count": len(positions),
            },
            positions=positions,
            total_value=Decimal(str(total_value)),
            total_return=Decimal(str(total_return)),
            return_pct=return_pct,
            position_count=len(positions),
        )

    async def _get_market_price(self, fund_id: int) -> Decimal | None:
        nav = await self._nav_repo.get_latest_nav(fund_id)
        return nav.unit_nav if nav else None

    async def _update_account_summary(self, user_id: int) -> None:
        account = await self.get_or_create_account(user_id)
        positions = await self.get_positions(user_id)
        positions_value = sum(p["current_value"] for p in positions)
        account.total_value = Decimal(str(float(account.cash_balance) + positions_value))
        abs_return = float(account.total_value) - float(account.initial_capital)
        account.total_return = Decimal(str(abs_return))
        return_pct = (Decimal(str(abs_return)) / account.initial_capital * Decimal("100")).quantize(Decimal("0.0001")) if float(account.initial_capital) > 0 else Decimal("0")
        account.return_pct = return_pct
        await self._account_repo.update(account)

    async def rebalance(
        self,
        user_id: int,
        target_weights: dict[int, Decimal],
    ) -> list[dict[str, Any]]:
        """Execute a full portfolio rebalance to target weights.

        Args:
            target_weights: {fund_id: target_weight} where weights sum to 1.0.
        Returns:
            List of executed order results.
        """
        summary = await self.get_portfolio_summary(user_id)
        total_value = Decimal(str(summary.total_value))
        positions = await self._position_repo.list_by_user(user_id)
        current: dict[int, Decimal] = {p.fund_id: p.shares * (await self._get_market_price(p.fund_id) or Decimal("0")) for p in positions}
        current_weights = {fid: val / total_value for fid, val in current.items()} if total_value > 0 else {}

        results: list[dict[str, Any]] = []
        for fid, target in target_weights.items():
            target_val = total_value * target
            cur_val = current.get(fid, Decimal("0"))
            diff = target_val - cur_val

            if abs(diff) < total_value * Decimal("0.01"):
                continue

            price = await self._get_market_price(fid)
            if not price or price <= Decimal("0"):
                continue

            if diff > 0:
                shares = (diff / price).quantize(Decimal("0.01"))
                order = await self.place_order(user_id, fid, "buy", shares, "market")
            else:
                shares = (abs(diff) / price).quantize(Decimal("0.01"))
                pos = next((p for p in positions if p.fund_id == fid), None)
                if not pos or pos.shares < shares:
                    shares = pos.shares if pos else Decimal("0")
                if shares <= Decimal("0"):
                    continue
                order = await self.place_order(user_id, fid, "sell", shares, "market")

            results.append({
                "fund_id": fid,
                "direction": "buy" if diff > 0 else "sell",
                "shares": float(shares),
                "order_id": order.order_id,
                "success": order.success,
                "status": order.status,
                "message": order.message,
            })

        return results
