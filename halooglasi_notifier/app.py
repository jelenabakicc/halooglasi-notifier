import logging
import sys
import time

from .config import Settings
from .filters import LocationFilter
from .notifiers import TelegramNotifier
from .service import ListingMonitor
from .sources import CetiriZidaSource, HaloOglasiSource
from .storage import PostgresListingStore, connect

log = logging.getLogger(__name__)


def build_monitor(settings: Settings) -> ListingMonitor:
    return ListingMonitor(
        sources=[HaloOglasiSource(), CetiriZidaSource()],
        store=PostgresListingStore(connect(settings.database_url)),
        notifier=TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id),
        location_filter=LocationFilter(settings.excluded_locations),
        min_price_drop=settings.min_price_drop,
    )


def run_forever(monitor: ListingMonitor, interval: int) -> None:
    log.info("Starting apartment monitor …")
    log.info("Check interval: %d seconds", interval)
    while True:
        try:
            monitor.check()
        except Exception:
            log.exception("Error during check")
        log.info("Sleeping %d seconds …", interval)
        time.sleep(interval)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    settings = Settings.from_env()
    monitor = build_monitor(settings)
    if settings.run_once:
        log.info("Running single check …")
        if not monitor.check():
            sys.exit(1)  # so cron and GitHub Actions show the failure
    else:
        run_forever(monitor, settings.check_interval)
