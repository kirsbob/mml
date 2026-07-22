"""Notification channel implementations."""

from __future__ import annotations

import logging
from typing import Any

from src.core.config import settings
from src.notification.base import BaseNotifier

logger = logging.getLogger(__name__)


class TelegramNotifier(BaseNotifier):
    """Telegram Bot notification channel.

    Requires: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID in .env / env vars.
    Setup: Create a bot via @BotFather, then start a chat and get the chat ID.
    Free: unlimited messages to personal chat via Telegram Bot API.
    """

    name = "telegram"

    async def send(self, title: str, body: str, **kwargs: Any) -> bool:
        token = getattr(settings, "telegram_bot_token", "") or ""
        chat_id = getattr(settings, "telegram_chat_id", "") or ""

        if not token or not chat_id:
            logger.debug("Telegram not configured (missing token or chat_id)")
            return False

        import asyncio

        text = f"*{title}*\n\n{body}"
        url = f"https://api.telegram.org/bot{token}/sendMessage"

        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    json={
                        "chat_id": chat_id,
                        "text": text,
                        "parse_mode": "Markdown",
                        "disable_web_page_preview": True,
                    },
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status == 200:
                        logger.info("Telegram notification sent to %s", chat_id)
                        return True
                    else:
                        body_text = await resp.text()
                        logger.warning("Telegram send failed: %s %s", resp.status, body_text[:200])
                        return False
        except ImportError:
            logger.warning("aiohttp not installed; Telegram requires: pip install aiohttp")
            return False
        except Exception as e:
            logger.error("Telegram send error: %s", e)
            return False

    async def health_check(self) -> bool:
        token = getattr(settings, "telegram_bot_token", "") or ""
        if not token:
            return False
        try:
            import aiohttp

            url = f"https://api.telegram.org/bot{token}/getMe"
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    return resp.status == 200
        except Exception:
            return False


class WeChatNotifier(BaseNotifier):
    """WeChat notification via ServerChan (PushPlus is similar).

    Requires: WECHAT_SENDKEY (ServerChan) or WECHAT_TOKEN (PushPlus).
    ServerChan: register at https://sct.ftqq.com, get SENDKEY. Free: 5 msg/day.
    PushPlus: register at https://www.pushplus.plus, get token. Free: 200 msg/day.
    """

    name = "wechat"

    async def send(self, title: str, body: str, **kwargs: Any) -> bool:
        sendkey = getattr(settings, "wechat_sendkey", "") or ""
        pushplus_token = getattr(settings, "wechat_pushplus_token", "") or ""

        if not sendkey and not pushplus_token:
            logger.debug("WeChat not configured")
            return False

        import asyncio

        try:
            import aiohttp

            if pushplus_token:
                url = "https://www.pushplus.plus/send"
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url,
                        json={"token": pushplus_token, "title": title, "content": body},
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            if data.get("code") == 200:
                                logger.info("PushPlus sent")
                                return True
            elif sendkey:
                url = f"https://sctapi.ftqq.com/{sendkey}.send"
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url,
                        data={"title": title, "desp": body},
                        timeout=aiohttp.ClientTimeout(total=10),
                    ) as resp:
                        if resp.status == 200:
                            logger.info("ServerChan sent")
                            return True
        except ImportError:
            logger.warning("aiohttp not installed")
        except Exception as e:
            logger.error("WeChat send error: %s", e)
        return False


class WebPushNotifier(BaseNotifier):
    """Web Push (Push API) notification channel.

    Requires: VAPID keys (webpush_vapid_private_key, webpush_vapid_public_key),
    subscriber endpoint/keys from browser service worker registration.
    Needs: pip install pywebpush
    """

    name = "webpush"

    async def send(self, title: str, body: str, **kwargs: Any) -> bool:
        try:
            from pywebpush import WebPusher, WebPushException
        except ImportError:
            logger.debug("pywebpush not installed")
            return False

        endpoint = kwargs.get("endpoint") or getattr(settings, "webpush_endpoint", "") or ""
        if not endpoint:
            logger.debug("WebPush not configured")
            return False

        try:
            subscription_info = {
                "endpoint": endpoint,
                "keys": {
                    "p256dh": kwargs.get("p256dh", ""),
                    "auth": kwargs.get("auth", ""),
                },
            }
            WebPusher(subscription_info).send(
                data=f"{title}\\n{body}",
                vapid_private_key=getattr(settings, "webpush_vapid_private_key", ""),
                vapid_claims={"sub": "mailto:admin@fundpilot.ai"},
            )
            logger.info("WebPush sent")
            return True
        except Exception as e:
            logger.error("WebPush send error: %s", e)
            return False


def get_available_notifiers() -> dict[str, BaseNotifier]:
    """Return instantiated notifiers for all configured channels."""
    notifiers: dict[str, BaseNotifier] = {}
    tg = TelegramNotifier()
    if getattr(settings, "telegram_bot_token", ""):
        notifiers["telegram"] = tg
    wc = WeChatNotifier()
    if getattr(settings, "wechat_sendkey", "") or getattr(settings, "wechat_pushplus_token", ""):
        notifiers["wechat"] = wc
    return notifiers


async def broadcast(
    title: str,
    body: str,
    channels: list[str] | None = None,
) -> dict[str, bool]:
    """Send notification to all configured channels."""
    results: dict[str, bool] = {}
    notifiers = get_available_notifiers()
    for name, notifier in notifiers.items():
        if channels and name not in channels:
            continue
        results[name] = await notifier.send(title, body)
    return results
