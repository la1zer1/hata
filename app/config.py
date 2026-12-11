import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    bot_token: str
    usernames: tuple[str, ...]
    chat_ids: tuple[int, ...]
    interval: int
    max_price: int
    max_mkad_km: int
    headless: bool
    run_once: bool


def load_config() -> Config:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is empty")
    users = tuple(
        item.strip().lstrip("@").lower()
        for item in os.environ.get("TELEGRAM_USERNAMES", "").split(",")
        if item.strip()
    )
    if not users:
        raise RuntimeError("TELEGRAM_USERNAMES is empty")
    return Config(
        bot_token=token,
        usernames=users,
        chat_ids=tuple(
            int(item.strip())
            for item in os.environ.get("TELEGRAM_CHAT_IDS", "").split(",")
            if item.strip()
        ),
        interval=max(60, int(os.environ.get("CHECK_INTERVAL_SECONDS", "180"))),
        max_price=int(os.environ.get("MAX_PRICE", "50000")),
        max_mkad_km=int(os.environ.get("MAX_MKAD_DISTANCE_KM", "10")),
        headless=os.environ.get("HEADLESS", "true").lower() != "false",
        run_once=os.environ.get("RUN_ONCE", "false").lower() == "true",
    )

