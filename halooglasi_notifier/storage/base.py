from collections.abc import Iterable
from typing import Protocol

from ..models import Listing, ListingSearch, PricePoint, StoredListing


class ListingStore(Protocol):
    def reported_prices(self) -> dict[str, int | None]:
        """Known listing ids with the last price the user was told about."""

    def save(self, listings: Iterable[Listing]) -> None: ...

    def find_recent(self) -> list[StoredListing]: ...

    def mark_reported(self, listing: Listing) -> None: ...


class ListingCatalog(Protocol):
    """What the API needs, read only."""

    def search(self, search: ListingSearch) -> list[StoredListing]:
        """Listings that are still on the site."""

    def find_recent(self) -> list[StoredListing]: ...

    def get(self, listing_id: str) -> StoredListing | None: ...

    def price_history(self, listing_id: str) -> list[PricePoint]: ...
