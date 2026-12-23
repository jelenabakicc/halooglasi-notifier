import os
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict

DEFAULT_CHECK_INTERVAL = 1800  # seconds
DEFAULT_MIN_PRICE_DROP = 5  # percent
EXCLUDED_LOCATIONS = ("ledine", "obrenovac", "lazarevac", "mladenovac")


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    telegram_bot_token: str
    telegram_chat_id: str
    database_url: str
    check_interval: int = DEFAULT_CHECK_INTERVAL
    run_once: bool = False
    min_price_drop: int = DEFAULT_MIN_PRICE_DROP
    excluded_locations: tuple[str, ...] = EXCLUDED_LOCATIONS

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        return cls(
            telegram_bot_token=env["TELEGRAM_BOT_TOKEN"],
            telegram_chat_id=env["TELEGRAM_CHAT_ID"],
            database_url=env["DATABASE_URL"],
            check_interval=int(env.get("CHECK_INTERVAL", DEFAULT_CHECK_INTERVAL)),
            run_once=env.get("RUN_ONCE", "0") == "1",
            min_price_drop=int(env.get("MIN_PRICE_DROP", DEFAULT_MIN_PRICE_DROP)),
        )
