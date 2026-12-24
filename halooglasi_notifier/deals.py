from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from statistics import median

from pydantic import BaseModel, ConfigDict

from .models import Listing

MIN_SIMILAR = 8
MAX_DIFFERENCE = 60  # percent, anything cheaper is probably a typo
# small apartments cost more per m², so compare only similar sizes
SIZE_TOLERANCE = Decimal("0.15")


class Deal(BaseModel):
    model_config = ConfigDict(frozen=True)

    difference: int  # percent, negative means cheaper
    municipality: str
    compared: int


class Market:
    """Listings that new ones are compared with."""

    def __init__(self, listings: Iterable[Listing]) -> None:
        self._by_municipality: dict[str, list[Listing]] = defaultdict(list)
        for listing in listings:
            self._by_municipality[listing.municipality].append(listing)

    def rate(self, listing: Listing) -> Deal | None:
        if not listing.municipality or not listing.area:
            return None
        smallest = listing.area * (1 - SIZE_TOLERANCE)
        largest = listing.area * (1 + SIZE_TOLERANCE)
        nearby = self._by_municipality.get(listing.municipality, [])
        return compare(
            listing, [other for other in nearby if other.area and smallest <= other.area <= largest]
        )


def compare(listing: Listing, similar: Iterable[Listing]) -> Deal | None:
    """Compares the price per m² with the median of similar listings."""
    price = listing.price_per_m2
    others = [
        other.price_per_m2
        for other in similar
        if other.id != listing.id and other.price_per_m2 is not None
    ]
    if price is None or len(others) < MIN_SIMILAR:
        return None
    difference = round((price / median(others) - 1) * 100)
    if difference < -MAX_DIFFERENCE:
        return None
    return Deal(difference=difference, municipality=listing.municipality, compared=len(others))
