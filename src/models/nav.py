from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.fund import Fund


class NavHistory(Base):
    __tablename__ = "nav_history"

    fund_id: Mapped[int] = mapped_column(ForeignKey("funds.id"), index=True, nullable=False)
    nav_date: Mapped[date] = mapped_column(Date, nullable=False, comment="净值日期")
    unit_nav: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, comment="单位净值")
    accum_nav: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="累计净值")
    adjusted_nav: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True, comment="复权净值")
    daily_return: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True, comment="日收益率%")
    fund_scale: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="当日规模")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="数据来源")
    nav_type: Mapped[str] = mapped_column(String(16), default="official", comment="official/estimated")

    fund: Mapped[Fund] = relationship("Fund", back_populates="nav_history")
