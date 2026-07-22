from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund
    from src.models.user import User


class SimulatedAccount(Base):
    __tablename__ = "simulated_accounts"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("1000000"), comment="初始资金")
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("1000000"), comment="现金余额")
    total_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="总资产")
    total_return: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="累计盈亏绝对金额")
    return_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="收益率百分比")
    currency: Mapped[str] = mapped_column(String(8), default="CNY")
    is_active: Mapped[bool] = mapped_column(default=True)

    user: Mapped[User] = relationship("User")


class SimulatedPosition(Base):
    __tablename__ = "simulated_positions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    shares: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("0"), comment="持有份额")
    avg_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="平均成本")
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="总成本")
    total_return: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="累计收益")
    return_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="收益率")

    user: Mapped[User] = relationship("User")
    fund: Mapped[Fund] = relationship("Fund")


class SimulatedOrder(Base):
    __tablename__ = "simulated_orders"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), default="market", comment="market/limit")
    direction: Mapped[str] = mapped_column(String(8), nullable=False, comment="buy/sell")
    requested_shares: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    filled_shares: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("0"))
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="成交价")
    limit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="限价")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="pending/partially_filled/filled/cancelled/rejected")
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True)
    commission: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user: Mapped[User] = relationship("User")
    fund: Mapped[Fund] = relationship("Fund")


class PendingOrder(Base):
    __tablename__ = "pending_orders"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, comment="buy/sell")
    shares: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    estimated_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    estimated_amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", comment="生成原因")
    priority: Mapped[str] = mapped_column(String(16), default="medium", comment="high/medium/low")
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="pending/executed/skipped")
    executed_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="manual", comment="manual/scheduled")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship("User")
    fund: Mapped[Fund] = relationship("Fund")
