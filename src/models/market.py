from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    pass


class MarketIndex(Base):
    __tablename__ = "market_indices"

    code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False, comment="指数代码")
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="指数名称")
    exchange: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="交易所")
    category: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="分类")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    history: Mapped[list[MarketIndexHistory]] = relationship("MarketIndexHistory", back_populates="index")


class MarketIndexHistory(Base):
    __tablename__ = "market_index_history"

    index_id: Mapped[int] = mapped_column(ForeignKey("market_indices.id"), nullable=False, comment="关联指数ID")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False, comment="交易日期")
    open_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    close_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    high_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    low_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(24, 2), nullable=True)
    change_pct: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    pe: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="市盈率")
    pb: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True, comment="市净率")
    turnover: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="换手率")

    index: Mapped[MarketIndex] = relationship("MarketIndex", back_populates="history")
