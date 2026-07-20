from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:
    pass


class News(Base):
    __tablename__ = "news"

    title: Mapped[str] = mapped_column(String(256), nullable=False, comment="标题")
    url: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False, comment="来源")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="分类")
    tags: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="标签，逗号分隔")
    is_analyzed: Mapped[bool] = mapped_column(Boolean, default=False)

    analysis: Mapped[list[NewsAnalysis]] = relationship("NewsAnalysis", back_populates="news")


class NewsAnalysis(Base):
    __tablename__ = "news_analysis"

    news_id: Mapped[int] = mapped_column(ForeignKey("news.id"), index=True, nullable=False)
    sentiment: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="positive/negative/neutral")
    sentiment_score: Mapped[float | None] = mapped_column(nullable=True, comment="-1 to 1")
    impact: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="high/medium/low")
    related_funds: Mapped[str | None] = mapped_column(String(512), nullable=True, comment="相关基金代码")
    related_sectors: Mapped[str | None] = mapped_column(String(256), nullable=True, comment="相关行业")
    analysis_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(32), nullable=True)

    news: Mapped[News] = relationship("News", back_populates="analysis")
