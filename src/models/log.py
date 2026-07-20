from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class SystemLog(Base):
    __tablename__ = "system_logs"

    level: Mapped[str] = mapped_column(String(16), nullable=False, comment="INFO/WARNING/ERROR")
    module: Mapped[str] = mapped_column(String(64), nullable=False, comment="模块名")
    action: Mapped[str] = mapped_column(String(128), nullable=False, comment="操作")
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True, comment="JSON详情")
    user_id: Mapped[int | None] = mapped_column(nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(nullable=True)
