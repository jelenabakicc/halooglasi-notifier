import os
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict

DEFAULT_CHECK_INTERVAL = 1800  # seconds
EXCLUDED_LOCATIONS = ("ledine", "obrenovac", "lazarevac", "mladenovac")


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    telegram_bot_token: str
    telegram_chat_id: str
    check_interval: int = DEFAULT_CHECK_INTERVAL
    run_once: bool = False
    seen_file: Path = Path("seen_ids.json")
    excluded_locations: tuple[str, ...] = EXCLUDED_LOCATIONS

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        return cls(
            telegram_bot_token=env["TELEGRAM_BOT_TOKEN"],
            telegram_chat_id=env["TELEGRAM_CHAT_ID"],
            check_interval=int(env.get("CHECK_INTERVAL", DEFAULT_CHECK_INTERVAL)),
            run_once=env.get("RUN_ONCE", "0") == "1",
            seen_file=Path(env.get("SEEN_FILE", "seen_ids.json")),
        )
