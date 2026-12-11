import asyncio
import logging

from playwright.async_api import async_playwright

from .config import load_config
from .scraper import Scraper
from .storage import Storage
from .telegram import Telegram


async def run() -> None:
    cfg = load_config()
    storage = Storage()
    telegram = Telegram(cfg.bot_token, cfg.usernames, cfg.chat_ids, storage)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=cfg.headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        scraper = Scraper(browser, cfg.max_price)
        while True:
            try:
                if not cfg.chat_ids:
                    await telegram.discover_recipients()
                items = await scraper.collect()
                if not items:
                    logging.warning("Объявления не получены; состояние не изменено")
                    if cfg.run_once:
                        return
                    await asyncio.sleep(cfg.interval)
                    continue
                if not storage.initialized():
                    for item in items:
                        storage.mark_seen(item.source, item.external_id)
                    storage.set_initialized()
                    logging.info("Создана стартовая база из %s объявлений", len(items))
                    await telegram.send_status(
                        f"✅ Мониторинг запущен. В стартовой базе {len(items)} объявлений; дальше придут только новые."
                    )
                    if cfg.run_once:
                        return
                    await asyncio.sleep(cfg.interval)
                    continue
                for item in items:
                    if storage.is_seen(item.source, item.external_id):
                        continue
                    item = await scraper.enrich(item)
                    if item.price is not None and item.price > cfg.max_price:
                        storage.mark_seen(item.source, item.external_id)
                        continue
                    if not scraper.within_mkad_limit(item, cfg.max_mkad_km):
                        storage.mark_seen(item.source, item.external_id)
                        continue
                    if await telegram.send(item):
                        storage.mark_seen(item.source, item.external_id)
                    await asyncio.sleep(2)
            except Exception:
                logging.exception("Ошибка цикла")
            if cfg.run_once:
                return
            await asyncio.sleep(cfg.interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run())

