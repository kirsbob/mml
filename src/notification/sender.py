from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate
from typing import Any

from src.core.config import settings

logger = logging.getLogger(__name__)


class EmailSender:
    """SMTP email sender with retry."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        user: str | None = None,
        password: str | None = None,
        use_ssl: bool | None = None,
        from_addr: str | None = None,
    ) -> None:
        self.host = host or settings.smtp_host
        self.port = port or settings.smtp_port
        self.user = user or settings.smtp_user
        self.password = password or settings.smtp_password
        self.use_ssl = settings.smtp_use_ssl if use_ssl is None else use_ssl
        self.from_addr = from_addr or settings.smtp_from or self.user

    @property
    def enabled(self) -> bool:
        return bool(settings.smtp_enabled and self.host and self.user and self.from_addr)

    async def send(
        self,
        to_addr: str,
        subject: str,
        html: str,
        text: str | None = None,
        attachments: list[tuple[str, bytes, str]] | None = None,
        retries: int = 3,
        timeout: float = 20.0,
    ) -> bool:
        if not self.enabled:
            logger.warning("SMTP disabled or not configured; skipping email to %s", to_addr)
            return False

        msg = MIMEMultipart("alternative" if not attachments else "mixed")
        if attachments:
            msg = MIMEMultipart("mixed")
            alt = MIMEMultipart("alternative")
            alt.attach(MIMEText(text or html, "plain", "utf-8"))
            alt.attach(MIMEText(html, "html", "utf-8"))
            msg.attach(alt)
            for filename, data, mime_type in attachments:
                part = MIMEApplication(data, _subtype=mime_type.split("/")[-1] if "/" in mime_type else "octet-stream")
                part.add_header("Content-Disposition", "attachment", filename=filename)
                msg.attach(part)
        else:
            msg.attach(MIMEText(text or html, "plain", "utf-8"))
            msg.attach(MIMEText(html, "html", "utf-8"))

        msg["From"] = self.from_addr
        msg["To"] = to_addr
        msg["Subject"] = subject
        msg["Date"] = formatdate(localtime=True)

        for attempt in range(1, retries + 1):
            try:
                await asyncio.to_thread(self._smtp_send, to_addr, msg.as_string(), timeout)
                logger.info("Email sent to %s (subject=%s, attempt=%d)", to_addr, subject, attempt)
                return True
            except Exception as e:
                logger.warning("Email send failed attempt %d/%d: %s", attempt, retries, e)
                if attempt < retries:
                    await asyncio.sleep(2 * attempt)
        logger.error("Email send failed after %d attempts to %s", retries, to_addr)
        return False

    def _smtp_send(self, to_addr: str, raw: str, timeout: float) -> None:
        if self.use_ssl:
            ctx = ssl.create_default_context()
            with smtplib.SMTP_SSL(self.host, self.port, timeout=timeout, context=ctx) as s:
                if self.password:
                    s.login(self.user, self.password)
                s.sendmail(self.from_addr, [to_addr], raw)
        else:
            with smtplib.SMTP(self.host, self.port, timeout=timeout) as s:
                s.starttls()
                if self.password:
                    s.login(self.user, self.password)
                s.sendmail(self.from_addr, [to_addr], raw)


def get_email_sender() -> EmailSender:
    return EmailSender()