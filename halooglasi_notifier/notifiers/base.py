from collections.abc import Sequence
from typing import Protocol

from ..models import Listing


class NotificationError(Exception):
    pass


class Notifier(Protocol):
    def notify_listing(self, listing: Listing) -> None: ...

    def notify_price_drop(self, listing: Listing, old_price: int) -> None: ...

    def notify_started(
        self, sources: Sequence[str], tracked: int, excluded: int, locations: Sequence[str]
    ) -> None: ...
