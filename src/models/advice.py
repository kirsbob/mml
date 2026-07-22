from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund


class AIAdvice(Base):
    __tablename__ = "ai_advice"

    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    advice_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="buy/hold/sell/reduce/watch")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True, comment="原因")
    risk: Mapped[str | None] = mapped_column(Text, nullable=True, comment="风险提示")
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, comment="置信度 0-1")
    estimated_return: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    time_horizon: Mapped[str | None] = mapped_column(String(16), nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)

    fund: Mapped[Fund] = relationship("Fund", back_populates="advice")


class RebalanceAdvice(Base):
    __tablename__ = "rebalance_advice"

    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True, nullable=False)
    advice_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="建议类型")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    risk: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)

    # Proposed allocation (JSON)
    proposed_allocation: Mapped[str | None] = mapped_column(Text, nullable=True, comment="建议配置")
    trade_plan: Mapped[str | None] = mapped_column(Text, nullable=True, comment="调仓计划")

    # Current vs proposed
    current_cash_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    proposed_cash_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="预估费用")
    expected_improvement: Mapped[str | None] = mapped_column(Text, nullable=True, comment="预期改善")
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Advice execution tracking
    status: Mapped[str] = mapped_column(String(20), default="pending", comment="pending/executed/skipped")
    direction: Mapped[str | None] = mapped_column(String(8), nullable=True, comment="buy/sell/hold")
    fund_code: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="关联基金代码")
    fund_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="关联基金名称")
    target_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="建议目标配比")
    current_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="当前配比")

    # Outcome evaluation
    nav_at_generation: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="生成时基金净值")
    nav_current: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="评估时基金净值")
    outcome_evaluated: Mapped[bool] = mapped_column(default=False, comment="是否已评估")
    outcome_verdict: Mapped[str] = mapped_column(String(16), default="pending", comment="pending/correct/incorrect/neutral")
