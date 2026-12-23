from collections.abc import Iterable
from decimal import Decimal
from typing import Protocol

from ..models import Listing


class ListingStore(Protocol):
    def reported_prices(self) -> dict[str, int | None]:
        """Known listing ids with the last price the user was told about."""

    def save(self, listings: Iterable[Listing]) -> None: ...

    def find_recent(
        self, municipality: str, min_area: Decimal, max_area: Decimal
    ) -> list[Listing]: ...

    def mark_reported(self, listing: Listing) -> None: ...
