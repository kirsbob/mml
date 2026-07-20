from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund
    from src.models.user import User


class Holding(Base):
    __tablename__ = "holdings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    shares: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("0"), comment="持有份额")
    cost_basis: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="成本价")
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="总成本")
    platform: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="持有平台")

    user: Mapped[User] = relationship("User", back_populates="holdings")
    fund: Mapped[Fund] = relationship("Fund")


class HoldingHistory(Base):
    __tablename__ = "holding_history"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False, comment="buy/sell/dividend")
    shares_change: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    platform: Mapped[str | None] = mapped_column(String(32), nullable=True)
    note: Mapped[str | None] = mapped_column(nullable=True)
