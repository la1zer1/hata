import html
import logging

import httpx

from .models import Listing
from .storage import Storage


class Telegram:
    def __init__(self, token: str, usernames: tuple[str, ...], chat_ids: tuple[int, ...], storage: Storage) -> None:
        self.base = f"https://api.telegram.org/bot{token}"
        self.usernames = usernames
        self.chat_ids = chat_ids
        self.storage = storage
        self.client = httpx.AsyncClient(timeout=30)

    async def discover_recipients(self) -> None:
        response = await self.client.get(f"{self.base}/getUpdates", params={"limit": 100})
        response.raise_for_status()
        for update in response.json().get("result", []):
            message = update.get("message") or update.get("edited_message") or {}
            chat = message.get("chat", {})
            username = str(chat.get("username", "")).lower()
            if username in self.usernames and chat.get("id"):
                self.storage.save_recipient(username, int(chat["id"]))

    async def send(self, listing: Listing) -> bool:
        chat_ids = self._recipient_ids()
        if not chat_ids:
            logging.warning("Получатели не найдены: оба пользователя должны нажать Start")
            return False
        text = self._format(listing)
        success = True
        for chat_id in chat_ids:
            try:
                if listing.image:
                    result = await self.client.post(
                        f"{self.base}/sendPhoto",
                        json={"chat_id": chat_id, "photo": listing.image, "caption": text, "parse_mode": "HTML"},
                    )
                    if result.status_code >= 400:
                        result = await self.client.post(
                            f"{self.base}/sendMessage",
                            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": False},
                        )
                else:
                    result = await self.client.post(
                        f"{self.base}/sendMessage",
                        json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": False},
                    )
                result.raise_for_status()
            except Exception:
                logging.exception("Ошибка отправки в Telegram chat_id=%s", chat_id)
                success = False
        return success

    async def send_status(self, text: str) -> None:
        for chat_id in self._recipient_ids():
            response = await self.client.post(
                f"{self.base}/sendMessage",
                json={"chat_id": chat_id, "text": text},
            )
            response.raise_for_status()

    def _recipient_ids(self) -> list[int]:
        return list(dict.fromkeys((*self.chat_ids, *self.storage.recipients(self.usernames))))

    @staticmethod
    def _format(item: Listing) -> str:
        price = f"{item.price:,} ₽/мес.".replace(",", " ") if item.price else "цена не распознана"
        parts = [
            f"<b>{html.escape(item.title[:180])}</b>",
            f"💰 {price}",
            f"📍 {html.escape(item.address[:300])}" if item.address else "",
            f"Источник: {html.escape(item.source)}",
            "",
            html.escape(item.description[:650]) if item.description else "",
            "",
            f'<a href="{html.escape(item.url, quote=True)}">Открыть объявление</a>',
        ]
        return "\n".join(x for x in parts if x != "")[:1024]

