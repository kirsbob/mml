from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    from src.models.portfolio import Portfolio
    from src.models.user import User


class Report(Base):
    __tablename__ = "reports"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    portfolio_id: Mapped[int | None] = mapped_column(ForeignKey("portfolios.id"), nullable=True)
    report_type: Mapped[str] = mapped_column(String(16), nullable=False, comment="daily/weekly/monthly")
    report_date: Mapped[date] = mapped_column(Date, nullable=False, comment="报告日期")
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    content_markdown: Mapped[str | None] = mapped_column(Text, nullable=True, comment="Markdown内容")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True, comment="摘要")
    market_review: Mapped[str | None] = mapped_column(Text, nullable=True, comment="市场回顾")
    fund_analysis: Mapped[str | None] = mapped_column(Text, nullable=True, comment="基金分析")
    portfolio_analysis: Mapped[str | None] = mapped_column(Text, nullable=True, comment="组合分析")
    risk_analysis: Mapped[str | None] = mapped_column(Text, nullable=True, comment="风险分析")
    suggestions: Mapped[str | None] = mapped_column(Text, nullable=True, comment="下阶段建议")
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_generated: Mapped[bool | None] = mapped_column(nullable=True)
    generated_at: Mapped[str | None] = mapped_column(nullable=True)

    user: Mapped[User] = relationship("User", back_populates="reports")
    portfolio: Mapped[Portfolio | None] = relationship("Portfolio", back_populates="reports")
