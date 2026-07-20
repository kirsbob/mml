from __future__ import annotations

import enum
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.advice import AIAdvice
    from src.models.analysis import FundAnalysis
    from src.models.nav import NavHistory
    from src.models.portfolio import PortfolioFund


class FundType(enum.Enum):
    OFFSITE = "offsite"  # 场外基金
    ETF = "etf"
    LOF = "lof"
    REIT = "reit"  # 预留
    MONEY_MARKET = "money_market"  # 货币基金
    BOND = "bond"  # 债券基金
    STOCK = "stock"  # 股票基金
    MIXED = "mixed"  # 混合基金
    INDEX = "index"  # 指数基金
    QDII = "qdii"


class FundStatus(enum.Enum):
    ACTIVE = "active"
    CLOSED = "closed"
    SUSPENDED = "suspended"
    LIQUIDATED = "liquidated"


class Fund(Base):
    __tablename__ = "funds"

    code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False, comment="基金代码")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="基金名称")
    fund_type: Mapped[FundType] = mapped_column(Enum(FundType), nullable=False, comment="基金类型")
    status: Mapped[FundStatus] = mapped_column(Enum(FundStatus), default=FundStatus.ACTIVE, nullable=False)

    # Basic info
    company: Mapped[str | None] = mapped_column(String(128), nullable=True, comment="基金公司")
    manager: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="基金经理")
    manager_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="基金经理ID")
    inception_date: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="成立日期")
    fund_scale: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True, comment="资产规模")

    # Target tracking
    track_index: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="跟踪指数")
    is_qdii: Mapped[bool] = mapped_column(Boolean, default=False)
    is_index: Mapped[bool] = mapped_column(Boolean, default=False)
    leverage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True, comment="杠杆倍数")

    # Risk
    risk_level: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="风险等级 1-5")
    star_rating: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="评级")

    # Fees
    manage_fee: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True, comment="管理费")
    custodian_fee: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True, comment="托管费")
    subscribe_fee: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True, comment="申购费")
    redeem_fee: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True, comment="赎回费")

    # Extra
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    investment_target: Mapped[str | None] = mapped_column(Text, nullable=True, comment="投资目标")
    investment_strategy: Mapped[str | None] = mapped_column(Text, nullable=True, comment="投资策略")
    benchmark: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="业绩比较基准")

    nav_history: Mapped[list[NavHistory]] = relationship("NavHistory", back_populates="fund")
    analysis: Mapped[list[FundAnalysis]] = relationship("FundAnalysis", back_populates="fund")
    portfolio_funds: Mapped[list[PortfolioFund]] = relationship("PortfolioFund", back_populates="fund")
    advice: Mapped[list[AIAdvice]] = relationship("AIAdvice", back_populates="fund")
