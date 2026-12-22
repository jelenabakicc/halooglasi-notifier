import logging
import time
from collections.abc import Sequence

from .filters import LocationFilter
from .models import Listing
from .notifiers import NotificationError, Notifier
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
        new: list[Listing] = []
        started: dict[str, list[Listing]] = {}

        for source in self._sources:
            listings = self._fetch(source)
            if any(id.startswith(f"{source.prefix}:") for id in seen):
                new.extend(listing for listing in listings if listing.id not in seen)
            elif listings:
                # first time on this site, don't spam with everything already there
                started[source.name] = listings

        if started:
            seen.update(listing.id for listings in started.values() for listing in listings)
            self._store.save(seen)
            self._report_start(started)

        excluded = {listing.id for listing in new if self._filter.excludes(listing)}
        to_send = [listing for listing in new if listing.id not in excluded]
        log.info("Found %d new listing(s).", len(to_send))

        # failed ones stay out of seen, so the next check tries them again
        sent = {listing.id for listing in to_send if self._send(listing)}
        self._store.save(seen | excluded | sent)

    def _report_start(self, started: dict[str, list[Listing]]) -> None:
        listings = [listing for found in started.values() for listing in found]
        excluded = sum(self._filter.excludes(listing) for listing in listings)
        tracked = len(listings) - excluded
        log.info("First run – saving %d existing listings without notifying.", tracked)
        try:
            self._notifier.notify_started(
                sources=list(started),
                tracked=tracked,
                excluded=excluded,
                locations=self._filter.excluded,
            )
        except NotificationError as error:
            log.error("Start message not sent: %s", error)

    def _send(self, listing: Listing) -> bool:
        try:
            self._notifier.notify_listing(listing)
        except NotificationError as error:
            log.error("Listing %s not sent: %s", listing.id, error)
            return False
        time.sleep(NOTIFY_DELAY)
        return True

    def _fetch(self, source: ListingSource) -> list[Listing]:
        try:
            listings = source.fetch()
        except Exception:
            log.exception("Error fetching from %s", source.name)
            return []
        # the same ad can show up on two pages
        return list({listing.id: listing for listing in listings}.values())
