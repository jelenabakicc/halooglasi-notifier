import logging
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from .deals import Deal, compare, size_range
from .filters import LocationFilter
from .models import Listing
from .notifiers import NotificationError, Notifier
from .sources import ListingSource
from .storage import ListingStore

log = logging.getLogger(__name__)

NOTIFY_DELAY = 1  # seconds


class ListingMonitor:
    def __init__(
        self,
        sources: Sequence[ListingSource],
        store: ListingStore,
        notifier: Notifier,
        location_filter: LocationFilter,
        min_price_drop: int = 5,  # percent
    ) -> None:
        self._sources = sources
        self._store = store
        self._notifier = notifier
        self._filter = location_filter
        self._min_price_drop = min_price_drop

    def check(self) -> bool:
        """Returns False if a site or a message failed."""
        ok = True
        known = self._store.reported_prices()
        new: list[Listing] = []
        cheaper: list[tuple[Listing, int]] = []
        started: dict[str, list[Listing]] = {}

        for source, listings in self._fetch_all():
            if listings is None:
                ok = False
                continue
            if any(id.startswith(f"{source.prefix}:") for id in known):
                new.extend(listing for listing in listings if listing.id not in known)
                old = [listing for listing in listings if listing.id in known]
                self._store.save(old)
                for listing in old:
                    old_price = known[listing.id]
                    if (
                        old_price is not None
                        and listing.price is not None
                        and self._is_big_drop(old_price, listing.price)
                        and not self._filter.excludes(listing)
                    ):
                        cheaper.append((listing, old_price))
            elif listings:
                # first time on this site, don't spam with everything already there
                started[source.name] = listings

        if started:
            self._store.save(listing for listings in started.values() for listing in listings)
            ok = self._report_start(started) and ok

        excluded = [listing for listing in new if self._filter.excludes(listing)]
        self._store.save(excluded)
        to_send = [listing for listing in new if listing not in excluded]
        log.info("Found %d new listing(s).", len(to_send))

        for listing in to_send:
            # if sending fails it isn't saved, so the next check tries again
            notify = partial(self._notifier.notify_listing, deal=self._rate(listing))
            if self._send(listing, notify):
                self._store.save([listing])
            else:
                ok = False

        log.info("Found %d price drop(s).", len(cheaper))
        for listing, old_price in cheaper:
            notify = partial(
                self._notifier.notify_price_drop, old_price=old_price, deal=self._rate(listing)
            )
            if self._send(listing, notify):
                self._store.mark_reported(listing)
            else:
                ok = False
        return ok

    def _rate(self, listing: Listing) -> Deal | None:
        if not listing.municipality or not listing.area:
            return None
        found = self._store.find_recent(listing.municipality, *size_range(listing.area))
        return compare(listing, [other for other in found if not self._filter.excludes(other)])

    def _is_big_drop(self, old: int, new: int) -> bool:
        return new < old and (old - new) * 100 >= old * self._min_price_drop

    def _report_start(self, started: dict[str, list[Listing]]) -> bool:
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
            return False
        return True

    def _send(self, listing: Listing, notify: Callable[[Listing], None]) -> bool:
        try:
            notify(listing)
        except NotificationError as error:
            log.error("Listing %s not sent: %s", listing.id, error)
            return False
        time.sleep(NOTIFY_DELAY)
        return True

    def _fetch_all(self) -> list[tuple[ListingSource, list[Listing] | None]]:
        # mostly waiting on the network, so one thread per site
        with ThreadPoolExecutor(max_workers=len(self._sources)) as pool:
            return list(zip(self._sources, pool.map(self._fetch, self._sources), strict=True))

    def _fetch(self, source: ListingSource) -> list[Listing] | None:
        try:
            listings = source.fetch()
        except Exception:
            log.exception("Error fetching from %s", source.name)
            return None
        # the same ad can show up on two pages
        return list({listing.id: listing for listing in listings}.values())
