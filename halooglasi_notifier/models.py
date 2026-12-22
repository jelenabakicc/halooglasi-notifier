from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class Listing(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # e.g. "halo:123"
    source: str
    title: str
    url: str
    location: str
    price: int | None = None  # EUR
    area: Decimal | None = None  # m²
    details: str = ""  # rooms, floor, heating...
    published: str = ""
