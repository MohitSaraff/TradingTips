"""Deliver the digest through a Telegram bot (plain HTTPS calls to the Bot API)."""

from __future__ import annotations

import requests

from tradingtips.config import Settings
from tradingtips.notify.base import Notifier, NotifyError, register

TELEGRAM_MAX_CHARS = 4096


def split_message(text: str, limit: int = TELEGRAM_MAX_CHARS) -> list[str]:
    """Split text into chunks within Telegram's size limit, breaking on line boundaries."""
    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        while len(line) > limit:  # a single oversized line
            if current:
                chunks.append(current)
                current = ""
            chunks.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            chunks.append(current)
            current = line
        else:
            current = candidate
    if current.strip():
        chunks.append(current)
    return chunks


@register
class TelegramNotifier(Notifier):
    name = "telegram"

    def __init__(self, bot_token: str, chat_id: str, timeout: float = 30) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout

    @classmethod
    def from_settings(cls, settings: Settings) -> TelegramNotifier:
        if not settings.telegram_bot_token or not settings.telegram_chat_id:
            raise NotifyError("Telegram needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
        return cls(settings.telegram_bot_token, settings.telegram_chat_id)

    def _deliver(self, subject: str, body: str) -> None:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        for chunk in split_message(body):
            try:
                response = requests.post(
                    url,
                    json={
                        "chat_id": self.chat_id,
                        "text": chunk,
                        "disable_web_page_preview": True,
                    },
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                # Do not include the exception text: it contains the URL with the bot token.
                raise NotifyError(f"Telegram request failed ({type(exc).__name__})") from None
            if not response.ok:
                raise NotifyError(
                    f"Telegram API returned {response.status_code}: {response.text[:200]}"
                )
