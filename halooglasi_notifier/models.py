from pydantic import BaseModel, ConfigDict


class Listing(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # e.g. "halo:123"
    source: str
    title: str
    url: str
    location: str
    price: str
    sqm: str
    date: str
