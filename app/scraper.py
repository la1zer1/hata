import asyncio
import logging
import math
import re
from urllib.parse import urljoin

from playwright.async_api import Browser, Page

from .models import Listing


SEARCHES = {
    "ЦИАН": [
        "https://www.cian.ru/cat.php?deal_type=rent&engine_version=2&maxprice=50000&offer_type=flat&region=1&room1=1&room2=1&type=4",
        "https://www.cian.ru/cat.php?deal_type=rent&engine_version=2&maxprice=50000&offer_type=flat&region=4593&room1=1&room2=1&type=4",
    ],
    "Авито": [
        "https://www.avito.ru/moskva_i_mo/kvartiry/sdam/na_dlitelnyy_srok/1-komnatnye,2-komnatnye-ASgBAQICAkSSA8gQ8AeQUg?cd=1&pmax=50000&s=104",
    ],
}

ID_PATTERNS = {
    "ЦИАН": re.compile(r"/rent/flat/(\d+)/?"),
    "Авито": re.compile(r"_(\d+)(?:\?|$)"),
}


class Scraper:
    def __init__(self, browser: Browser, max_price: int) -> None:
        self.browser = browser
        self.max_price = max_price

    async def collect(self) -> list[Listing]:
        found: dict[tuple[str, str], Listing] = {}
        for source, urls in SEARCHES.items():
            for url in urls:
                try:
                    for item in await self._search(source, url):
                        found[(source, item.external_id)] = item
                except Exception:
                    logging.exception("Ошибка чтения %s", source)
                await asyncio.sleep(4)
        return list(found.values())

    async def enrich(self, item: Listing) -> Listing:
        page = await self.browser.new_page()
        try:
            await page.goto(item.url, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(1500)
            title = await self._meta(page, "meta[property='og:title']")
            description = await self._meta(page, "meta[property='og:description']")
            image = await self._meta(page, "meta[property='og:image']")
            if title:
                item.title = title
            if description:
                item.description = description
            if image:
                item.image = image
            body = (await page.locator("body").inner_text())[:20_000]
            markup = await page.content()
            item.address = self._address(body)
            item.latitude, item.longitude = self._coordinates(markup)
            if item.price is None:
                item.price = self._price(body)
            return item
        finally:
            await page.close()

    async def _search(self, source: str, search_url: str) -> list[Listing]:
        page = await self.browser.new_page()
        try:
            await page.goto(search_url, wait_until="domcontentloaded", timeout=60_000)
            await page.wait_for_timeout(2500)
            body = (await page.locator("body").inner_text())[:3000]
            if any(word in body.lower() for word in ("доступ ограничен", "подтвердите, что вы не робот", "captcha")):
                raise RuntimeError(f"{source}: антибот-блокировка")
            anchors = await page.locator("a[href]").evaluate_all(
                "els => els.map(a => ({href:a.href, text:(a.closest('article') || a.parentElement)?.innerText || a.innerText, img:(a.closest('article') || a.parentElement)?.querySelector('img')?.src || ''}))"
            )
            result: list[Listing] = []
            pattern = ID_PATTERNS[source]
            for anchor in anchors:
                href = urljoin(search_url, anchor.get("href", ""))
                match = pattern.search(href)
                if not match:
                    continue
                text = re.sub(r"\s+", " ", anchor.get("text", "")).strip()
                price = self._price(text)
                if price is not None and price > self.max_price:
                    continue
                if not self._one_or_two_rooms(text):
                    continue
                result.append(
                    Listing(
                        source=source,
                        external_id=match.group(1),
                        url=href.split("?")[0],
                        title=text[:180] or f"Новое объявление на {source}",
                        price=price,
                        image=anchor.get("img", ""),
                    )
                )
            return result
        finally:
            await page.close()

    @staticmethod
    async def _meta(page: Page, selector: str) -> str:
        node = page.locator(selector).first
        return (await node.get_attribute("content") or "").strip() if await node.count() else ""

    @staticmethod
    def _price(text: str) -> int | None:
        match = re.search(r"(\d[\d\s\u00a0]{3,8})\s*₽", text)
        return int(re.sub(r"\D", "", match.group(1))) if match else None

    @staticmethod
    def _one_or_two_rooms(text: str) -> bool:
        low = text.lower()
        return bool(re.search(r"(?:^|\D)[12][\s-]*(?:комн|к\.)", low)) and "студ" not in low

    @staticmethod
    def _address(text: str) -> str:
        for line in text.splitlines():
            clean = line.strip()
            if 8 < len(clean) < 300 and any(x in clean.lower() for x in ("москва", "область", "улица", "шоссе", "проспект")):
                return clean
        return ""

    @staticmethod
    def _coordinates(markup: str) -> tuple[float | None, float | None]:
        patterns = (
            r'["\']lat(?:itude)?["\']\s*:\s*([0-9.]+).{0,120}?["\'](?:lng|lon|longitude)["\']\s*:\s*([0-9.]+)',
            r'["\'](?:lng|lon|longitude)["\']\s*:\s*([0-9.]+).{0,120}?["\']lat(?:itude)?["\']\s*:\s*([0-9.]+)',
        )
        first = re.search(patterns[0], markup, re.S | re.I)
        if first:
            return float(first.group(1)), float(first.group(2))
        second = re.search(patterns[1], markup, re.S | re.I)
        if second:
            return float(second.group(2)), float(second.group(1))
        return None, None

    @staticmethod
    def within_mkad_limit(item: Listing, outside_km: int) -> bool:
        """Approximation: MKAD is an ~18 km radius around central Moscow."""
        if item.latitude is None or item.longitude is None:
            return item.address.lower().startswith("москва") or " москва" in item.address.lower()
        lat1, lon1 = math.radians(55.7558), math.radians(37.6173)
        lat2, lon2 = math.radians(item.latitude), math.radians(item.longitude)
        dlat, dlon = lat2 - lat1, lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        from_center = 6371.0 * 2 * math.asin(math.sqrt(a))
        return from_center <= 18.0 + outside_km

