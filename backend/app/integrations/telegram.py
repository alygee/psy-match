from collections.abc import Callable

import httpx2 as httpx

from app.config import get_settings

API_BASE = "https://api.telegram.org"


class TelegramError(Exception):
    """Ошибка доставки. Сообщение не содержит токен бота."""


class TelegramClient:
    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._transport = transport
        self._timeout = timeout

    def send(self, text: str) -> None:
        payload = {"chat_id": self._chat_id, "text": text, "disable_web_page_preview": True}
        try:
            with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
                response = client.post(f"{API_BASE}/bot{self._bot_token}/sendMessage", json=payload)
        except httpx.HTTPError as exc:
            raise TelegramError(f"Telegram request failed: {type(exc).__name__}") from None
        if response.status_code != 200:
            raise TelegramError(f"Telegram API returned {response.status_code}")


def get_telegram_sender() -> Callable[[str], None] | None:
    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        return None
    return TelegramClient(settings.telegram_bot_token, settings.telegram_chat_id).send
