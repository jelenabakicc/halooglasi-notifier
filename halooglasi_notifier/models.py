from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class Listing(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # e.g. "halo:123"
    source: str
    title: str
    url: str
    location: str
    municipality: str = ""
    price: int | None = None  # EUR
    area: Decimal | None = None  # m²
    details: str = ""  # rooms, floor, heating...
    published: str = ""

    @property
    def price_per_m2(self) -> Decimal | None:
        if not self.price or not self.area:
            return None
        return self.price / self.area
