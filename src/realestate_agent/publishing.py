import json
import os
import urllib.error
import urllib.request

from .compliance import check_ad_text
from .models import GroupCandidate


class PublishError(RuntimeError):
    pass


class TelegramPublisher:
    """Send one approved message via the official Telegram Bot API."""

    API = "https://api.telegram.org"

    def __init__(self, token: str | None = None, allowed_chat_ids: set[str] | None = None):
        self.token = token or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        configured = os.environ.get("TELEGRAM_ALLOWED_CHAT_IDS", "")
        self.allowed_chat_ids = allowed_chat_ids if allowed_chat_ids is not None else {
            item.strip() for item in configured.split(",") if item.strip()
        }

    def publish(self, candidate: GroupCandidate, text: str, *, approved: bool = False) -> dict:
        if not approved:
            raise PublishError("Публикация требует явного ручного подтверждения (approved=True).")
        if candidate.platform.casefold() != "telegram":
            raise PublishError("Поддерживается только Telegram Bot API.")
        if candidate.allows_ads is not True or not candidate.rules_checked:
            raise PublishError("Нужно подтвердить правила группы и разрешение рекламы.")
        if not candidate.chat_id or candidate.chat_id not in self.allowed_chat_ids:
            raise PublishError("chat_id отсутствует в TELEGRAM_ALLOWED_CHAT_IDS.")
        check = check_ad_text(text)
        if not check.ok:
            raise PublishError("Проверка объявления не пройдена: " + " ".join(check.issues))
        if not self.token:
            raise PublishError("Не задан TELEGRAM_BOT_TOKEN.")

        payload = json.dumps({"chat_id": candidate.chat_id, "text": text, "disable_web_page_preview": True}).encode()
        request = urllib.request.Request(
            f"{self.API}/bot{self.token}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise PublishError(f"Ошибка запроса к Telegram Bot API: {exc}") from exc
        if not result.get("ok"):
            raise PublishError(f"Telegram Bot API отклонил сообщение: {result.get('description', 'неизвестная ошибка')}")
        return result["result"]
