from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund
    from src.models.report import Report
    from src.models.user import User


class Portfolio(Base):
    __tablename__ = "portfolios"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="组合名称")
    investment_goal: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="投资目标")
    risk_tolerance: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="low/medium/high")
    total_value: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="总市值")
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="总成本")
    total_return: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="总收益率")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    strategy: Mapped[str | None] = mapped_column(Text, nullable=True, comment="策略描述")

    user: Mapped[User] = relationship("User", back_populates="portfolios")
    funds: Mapped[list[PortfolioFund]] = relationship("PortfolioFund", back_populates="portfolio")
    reports: Mapped[list[Report]] = relationship("Report", back_populates="portfolio")


class PortfolioFund(Base):
    __tablename__ = "portfolio_funds"

    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True, nullable=False)
    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    target_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="目标比例")
    current_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="当前比例")
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="下限")
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="上限")
    rebalance_priority: Mapped[int | None] = mapped_column(nullable=True, comment="调仓优先级")

    portfolio: Mapped[Portfolio] = relationship("Portfolio", back_populates="funds")
    fund: Mapped[Fund] = relationship("Fund", back_populates="portfolio_funds")
