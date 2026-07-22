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
        position_analysis: dict[str, Any] | None = None,
        market_snapshot: list[dict[str, Any]] | None = None,
        period_returns: dict[str, Any] | None = None,
        news_references: list[dict[str, str]] | None = None,
        macro_indicators: list[dict[str, Any]] | None = None,
        advice_stats: dict[str, Any] | None = None,
        manager_change_status: dict[str, Any] | None = None,
        actionable_suggestions: list[dict[str, Any]] | None = None,
        tomorrow_outlook: dict[str, Any] | None = None,
        market_data: dict[str, Any] | None = None,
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
            position_analysis=position_analysis,
            market_snapshot=market_snapshot,
            period_returns=period_returns,
            news_references=news_references,
            macro_indicators=macro_indicators,
            advice_stats=advice_stats,
            manager_change_status=manager_change_status,
            actionable_suggestions=actionable_suggestions,
            tomorrow_outlook=tomorrow_outlook,
            market_data=market_data,
        )
        return await self.sender.send(to_addr, subject, html, text)

    async def send_report_email(
        self,
        report_id: int,
        report_title: str,
        report_markdown: str,
        pdf_path: str | None = None,
    ) -> bool:
        """Email a report with optional PDF attachment."""
        to_addr = settings.smtp_to
        if not to_addr:
            logger.warning("SMTP_TO not configured; cannot send report email")
            return False

        subject = f"【FundPilot】报告: {report_title} · {settings.app_version}"

        html_body = f"""<html><body style="font-family:sans-serif;max-width:640px;margin:0 auto">
<h2>{report_title}</h2>
<pre style="white-space:pre-wrap;background:#f5f5f5;padding:16px;border-radius:8px">{report_markdown}</pre>
<p style="color:#999;font-size:12px;margin-top:24px;border-top:1px solid #eee;padding-top:12px">
免责声明：本报告仅供决策参考，不构成投资建议，不保证收益。FundPilot AI v{settings.app_version}</p>
</body></html>"""

        text_body = f"{report_title}\n\n{report_markdown}\n\n免责声明：本报告仅供决策参考，不构成投资建议，不保证收益。"

        attachments = []
        if pdf_path:
            try:
                with open(pdf_path, "rb") as f:
                    attachments.append(("report.pdf", f.read(), "application/pdf"))
            except Exception as e:
                logger.warning("Failed to attach PDF: %s", e)

        return await self.sender.send(to_addr, subject, html_body, text_body, attachments)

    async def send_alert_notification(
        self, alert_type: str, title: str, description: str = ""
    ) -> bool:
        """Send a standalone risk alert notification."""
        to_addr = settings.smtp_to
        if not to_addr:
            return False

        subject = f"【FundPilot 告警】{title}"
        html_body = f"""<html><body style="font-family:sans-serif"><h3 style="color:#dc3545">⚠️ {title}</h3><p>{description}</p><p style="color:#999;font-size:12px">告警类型: {alert_type} · FundPilot AI</p></body></html>"""
        text_body = f"⚠️ {title}\n\n{description}\n\n告警类型: {alert_type} · FundPilot AI"

        return await self.sender.send(to_addr, subject, html_body, text_body)