import logging
import time
from collections.abc import Sequence

from .filters import LocationFilter
from .models import Listing
from .notifiers import Notifier
from .sources import ListingSource
from .storage import SeenStore

log = logging.getLogger(__name__)

NOTIFY_DELAY = 1  # seconds


class ListingMonitor:
    def __init__(
        self,
        sources: Sequence[ListingSource],
        store: SeenStore,
        notifier: Notifier,
        location_filter: LocationFilter,
    ) -> None:
        self._sources = sources
        self._store = store
        self._notifier = notifier
        self._filter = location_filter

    def check(self) -> None:
        seen = self._store.load()
        listings = self._fetch_all()

        if not seen:
            self._start_tracking(listings)
            return

        new = [
            listing
            for listing in listings
            if listing.id not in seen and not self._filter.excludes(listing)
        ]
        if new:
            log.info("Found %d new listing(s)!", len(new))
            for listing in new:
                self._notifier.notify_listing(listing)
                time.sleep(NOTIFY_DELAY)
        else:
            log.info("No new listings.")

        self._store.save(seen | {listing.id for listing in listings})

    def _start_tracking(self, listings: list[Listing]) -> None:
        # first run, don't spam with everything already on the site
        excluded = sum(self._filter.excludes(listing) for listing in listings)
        tracked = len(listings) - excluded
        log.info("First run – saving %d existing listings without notifying.", tracked)
        self._store.save({listing.id for listing in listings})
        self._notifier.notify_started(
            sources=[source.name for source in self._sources],
            tracked=tracked,
            excluded=excluded,
            locations=self._filter.excluded,
        )

    def _fetch_all(self) -> list[Listing]:
        listings: list[Listing] = []
        for source in self._sources:
            try:
                listings.extend(source.fetch())
            except Exception:
                log.exception("Error fetching from %s", source.name)
        # the same ad can show up on two pages
        return list({listing.id: listing for listing in listings}.values())
