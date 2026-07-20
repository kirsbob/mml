from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund


class FundAnalysis(Base):
    __tablename__ = "fund_analysis"

    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="分析类型")
    period: Mapped[str] = mapped_column(String(16), nullable=False, comment="1w/1m/3m/6m/1y/3y/5y")

    return_rate: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    annual_return: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    max_drawdown: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    volatility: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    sharpe: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    alpha: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    beta: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    tracking_error: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    information_ratio: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    win_rate: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    avg_win: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    avg_loss: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)

    analysis_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)

    fund: Mapped[Fund] = relationship("Fund", back_populates="analysis")


class MarketAnalysis(Base):
    __tablename__ = "market_analysis"

    analysis_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="daily/weekly/monthly")
    period_start: Mapped[str] = mapped_column(String(16), nullable=False)
    period_end: Mapped[str] = mapped_column(String(16), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_events: Mapped[str | None] = mapped_column(Text, nullable=True)
    sector_performance: Mapped[str | None] = mapped_column(Text, nullable=True, comment="JSON")
    market_sentiment: Mapped[str | None] = mapped_column(String(16), nullable=True)
    risk_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    analysis_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)


class MacroAnalysis(Base):
    __tablename__ = "macro_analysis"

    analysis_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="daily/weekly/monthly")
    period: Mapped[str] = mapped_column(String(16), nullable=False)
    gdp_forecast: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cpi: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    pmi: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    interest_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    money_supply: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="M2")
    policy_direction: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="宽松/紧缩/中性")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)
