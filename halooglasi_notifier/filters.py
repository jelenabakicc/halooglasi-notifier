import re
from collections.abc import Iterable

from .models import Listing


class LocationFilter:
    def __init__(self, excluded: Iterable[str]) -> None:
        self.excluded = tuple(excluded)
        # whole words only, "Lazarevacki drum" is a street in Belgrade
        names = "|".join(re.escape(name) for name in self.excluded)
        self._pattern = re.compile(rf"\b({names})\b", re.IGNORECASE) if names else None

    def excludes(self, listing: Listing) -> bool:
        if self._pattern is None:
            return False
        return self._pattern.search(f"{listing.location} {listing.title}") is not None
