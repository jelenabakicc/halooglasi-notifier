from collections.abc import Iterable
from typing import Protocol

from ..models import Listing


class ListingStore(Protocol):
    def known_ids(self) -> set[str]: ...

    def save(self, listings: Iterable[Listing]) -> None: ...
