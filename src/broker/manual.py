from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.repository.base import Repository
from src.repository.nav_repository import NavHistoryRepository
from src.trading.engine import TradingEngine
from src.trading.models import PendingOrder

logger = logging.getLogger(__name__)


class PendingOrderRepository(Repository[PendingOrder]):
    def _model(self) -> type[PendingOrder]:
        return PendingOrder

    async def list_by_user(self, user_id: int, status: str | None = None, limit: int = 50) -> list[PendingOrder]:
        stmt = select(PendingOrder).where(PendingOrder.user_id == user_id)
        if status:
            stmt = stmt.where(PendingOrder.status == status)
        stmt = stmt.order_by(PendingOrder.id.desc()).limit(limit)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_today_pending(self, user_id: int) -> list[PendingOrder]:
        from datetime import date
        from sqlalchemy import cast, Date
        stmt = (
            select(PendingOrder)
            .where(PendingOrder.user_id == user_id)
            .where(cast(PendingOrder.created_at, Date) == date.today())
            .order_by(PendingOrder.priority, PendingOrder.id)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())


class ManualBroker:
    def __init__(
        self,
        session_factory: type[AsyncSession] | None,
        pending_repo: PendingOrderRepository,
        nav_repo: NavHistoryRepository,
        trading_engine: TradingEngine,
    ) -> None:
        self._session_factory = session_factory
        self._pending_repo = pending_repo
        self._nav_repo = nav_repo
        self._engine = trading_engine

    async def generate_daily_instructions(self, user_id: int = 1) -> list[dict[str, Any]]:
        summary = await self._engine.get_portfolio_summary(user_id)
        instructions: list[dict[str, Any]] = []

        for pos in summary.positions:
            fid = pos["fund_id"]
            nav = await self._nav_repo.get_latest_nav(fid)
            if not nav:
                continue
            price = float(nav.unit_nav)
            shares = Decimal(str(pos["shares"]))
            cost = pos["avg_cost"] or 0
            return_pct = ((price - cost) / cost * 100) if cost > 0 else 0

            # Look up fund analysis metrics for smarter thresholds
            try:
                from src.repository.fund_repository import FundRepository
                fund_repo = FundRepository(self._nav_repo._session)
                fund = await fund_repo.get(fid)
                fund_name = fund.name if fund else ""
            except Exception:
                fund_name = ""

            # Risk-based thresholds
            if return_pct > 20:
                sell_shares = (shares * Decimal("0.3")).quantize(Decimal("0.01"))
                instructions.append({
                    "fund_id": fid,
                    "direction": "sell",
                    "shares": sell_shares,
                    "reason": f"收益 {return_pct:.1f}% > 20%，建议止盈 30%",
                    "priority": "high",
                })
            elif return_pct > 10:
                sell_shares = (shares * Decimal("0.15")).quantize(Decimal("0.01"))
                instructions.append({
                    "fund_id": fid,
                    "direction": "sell",
                    "shares": sell_shares,
                    "reason": f"收益 {return_pct:.1f}%，建议获利减持 15%",
                    "priority": "medium",
                })
            elif return_pct < -15:
                buy_shares = (shares * Decimal("0.2")).quantize(Decimal("0.01"))
                instructions.append({
                    "fund_id": fid,
                    "direction": "buy",
                    "shares": buy_shares,
                    "reason": f"亏损 {return_pct:.1f}% < -15%，触发分批补仓",
                    "priority": "high",
                })
            elif return_pct < -8:
                buy_shares = (shares * Decimal("0.1")).quantize(Decimal("0.01"))
                instructions.append({
                    "fund_id": fid,
                    "direction": "buy",
                    "shares": buy_shares,
                    "reason": f"亏损 {return_pct:.1f}%，建议适度补仓",
                    "priority": "medium",
                })

        return instructions

    async def save_daily_instructions(self, user_id: int = 1) -> list[PendingOrder]:
        raw = await self.generate_daily_instructions(user_id)
        saved = []
        for item in raw:
            nav = await self._nav_repo.get_latest_nav(item["fund_id"])
            price = nav.unit_nav if nav else Decimal("1")
            amount = (item["shares"] * price).quantize(Decimal("0.0001"))
            po = PendingOrder(
                user_id=user_id,
                fund_id=item["fund_id"],
                direction=item["direction"],
                shares=item["shares"],
                estimated_price=price,
                estimated_amount=amount,
                reason=item["reason"],
                priority=item["priority"],
                source="scheduled",
            )
            po = await self._pending_repo.add(po)
            saved.append(po)
        logger.info("Saved %d daily instructions for user %d", len(saved), user_id)
        return saved

    async def get_pending_instructions(self, user_id: int) -> list[dict[str, Any]]:
        rows = await self._pending_repo.list_by_user(user_id, status="pending")
        result = []
        for r in rows:
            result.append({
                "id": r.id,
                "fund_id": r.fund_id,
                "direction": r.direction,
                "shares": float(r.shares),
                "estimated_price": float(r.estimated_price),
                "estimated_amount": float(r.estimated_amount),
                "reason": r.reason,
                "priority": r.priority,
                "status": r.status,
                "notes": r.notes or "",
            })
        return result

    async def mark_instruction(self, instruction_id: int, status: str, notes: str = "") -> bool:
        po = await self._pending_repo.get(instruction_id)
        if not po:
            return False
        from datetime import datetime
        updates: dict[str, Any] = {"status": status}
        if status == "executed":
            updates["executed_at"] = datetime.now().isoformat()
        if notes:
            updates["notes"] = notes
        await self._pending_repo.update_fields(instruction_id, **updates)
        return True

    async def place_order(
        self,
        user_id: int,
        fund_id: int,
        direction: str,
        shares: Decimal,
        order_type: str = "market",
        limit_price: Decimal | None = None,
    ) -> dict[str, Any]:
        result = await self._engine.place_order(user_id, fund_id, direction, shares, order_type, limit_price)
        return {
            "order_id": result.order_id,
            "success": result.success,
            "status": result.status,
            "message": result.message,
            "filled_shares": float(result.filled_shares),
            "price": float(result.price) if result.price else None,
            "total_amount": float(result.total_amount),
        }

    async def cancel_order(self, order_id: int, user_id: int) -> bool:
        return await self._engine.cancel_order(order_id, user_id)
