from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class RiskRule(Base):
    __tablename__ = "risk_rules"

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, comment="全局规则为None")
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="max_position/single_fund/sector/drawdown/take_profit/stop_loss/consecutive_loss")
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    params: Mapped[str | None] = mapped_column(Text, nullable=True, comment="JSON参数")
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="warning", comment="warning/error/critical")


class RiskAlert(Base):
    __tablename__ = "risk_alerts"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    portfolio_id: Mapped[int | None] = mapped_column(ForeignKey("portfolios.id"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, comment="warning/error/critical")
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    related_funds: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="JSON")
    metric_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    threshold_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
