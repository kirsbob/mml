from __future__ import annotations

import logging
from typing import Any

from src.core.config import settings
from src.notification.sender import EmailSender, get_email_sender
from src.notification.templates import render_daily_email

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, sender: EmailSender | None = None) -> None:
        self.sender = sender or get_email_sender()

    async def send_daily_digest(
        self,
        portfolio_name: str,
        summary: dict[str, Any],
        positions: list[dict[str, Any]],
        suggestions: list[dict[str, Any]],
        optimization: dict[str, Any],
        alerts: list[dict[str, Any]],
        ai_summary: str = "",
        period_label: str = "每日复盘",
    ) -> bool:
        to_addr = settings.smtp_to
        if not to_addr:
            logger.warning("SMTP_TO not configured; no recipient for digest")
            return False

        subject = f"【FundPilot】{period_label} · {portfolio_name} · {settings.app_version}"
        html, text = render_daily_email(
            portfolio_name=portfolio_name,
            summary=summary,
            positions=positions,
            suggestions=suggestions,
            optimization=optimization,
            alerts=alerts,
            ai_summary=ai_summary,
            period_label=period_label,
        )
        return await self.sender.send(to_addr, subject, html, text)