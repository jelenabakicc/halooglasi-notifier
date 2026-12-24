import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import DataError

from .config import EXCLUDED_LOCATIONS
from .deals import Deal, Market
from .filters import LocationFilter
from .models import ListingSearch, PricePoint, StoredListing
from .storage import ListingCatalog, PostgresListingStore, connect

WEB_PAGE = Path(__file__).parent / "web"


class ListingQuery(ListingSearch):
    model_config = ConfigDict(extra="forbid")

    sort: Literal["newest", "price", "price_per_m2", "deal"] = "newest"
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)


class ListingOut(BaseModel):
    id: str
    source: str
    title: str
    url: str
    location: str
    municipality: str
    details: str
    price: int | None
    area: float | None
    price_per_m2: float | None
    deal: Deal | None
    first_seen_at: datetime
    last_seen_at: datetime


class ListingDetails(ListingOut):
    price_history: list[PricePoint]


class ListingPage(BaseModel):
    total: int
    items: list[ListingOut]


class Municipality(BaseModel):
    name: str
    listings: int


def create_app(catalog: ListingCatalog | None = None) -> FastAPI:
    listings = catalog or PostgresListingStore(connect(os.environ["DATABASE_URL"]))
    excluded = LocationFilter(EXCLUDED_LOCATIONS)
    app = FastAPI(title="Halo Oglasi Notifier")

    @app.exception_handler(DataError)
    def invalid_value(request: Request, error: DataError) -> JSONResponse:
        # e.g. a number too big for the database
        return JSONResponse({"detail": "Invalid value"}, status_code=422)

    def search(query: ListingSearch) -> list[StoredListing]:
        return [found for found in listings.search(query) if not excluded.excludes(found)]

    def load_market() -> Market:
        return Market(item for item in listings.find_recent() if not excluded.excludes(item))

    @app.get("/api/listings")
    def list_listings(query: Annotated[ListingQuery, Query()]) -> ListingPage:
        market = load_market()
        items = [to_out(listing, market.rate(listing)) for listing in search(query)]
        # sorted here because the rating is not in the database
        items.sort(key=lambda item: sort_key(item, query.sort))
        return ListingPage(total=len(items), items=items[query.offset : query.offset + query.limit])

    @app.get("/api/listings/{listing_id}")
    def get_listing(listing_id: str) -> ListingDetails:
        listing = listings.get(listing_id)
        if listing is None:
            raise HTTPException(404, "Listing not found")
        return ListingDetails(
            **to_out(listing, load_market().rate(listing)).model_dump(),
            price_history=listings.price_history(listing_id),
        )

    @app.get("/api/municipalities")
    def list_municipalities() -> list[Municipality]:
        counts = Counter(listing.municipality for listing in search(ListingSearch()))
        return [
            Municipality(name=name, listings=count) for name, count in counts.most_common() if name
        ]

    app.frontend("/", directory=WEB_PAGE, fallback=None)
    return app


def to_out(listing: StoredListing, deal: Deal | None) -> ListingOut:
    per_m2 = listing.price_per_m2
    return ListingOut(
        **listing.model_dump(),
        price_per_m2=round(float(per_m2), 2) if per_m2 is not None else None,
        deal=deal,
    )


def sort_key(item: ListingOut, sort: str) -> tuple[bool, float, str]:
    value: float | None
    if sort == "price":
        value = item.price
    elif sort == "price_per_m2":
        value = item.price_per_m2
    elif sort == "deal":
        value = item.deal.difference if item.deal else None
    else:
        value = -item.first_seen_at.timestamp()
    # missing values go last, the id keeps pages stable
    return value is None, value or 0, item.id
