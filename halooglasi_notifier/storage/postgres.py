from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, create_engine, func, make_url, select, update
from sqlalchemy.orm import Session, aliased

from ..models import Listing, ListingSearch, PricePoint, StoredListing
from .tables import ListingRow, PriceRow

RECENT = timedelta(days=90)
# long enough to survive one check that missed the ad
STILL_LISTED = timedelta(hours=1)


def connect(url: str) -> Engine:
    return create_engine(
        make_url(url).set(drivername="postgresql+psycopg"),
        # the connection sits idle while pages are fetched, and Neon may drop it
        pool_pre_ping=True,
        # Neon's pooled connections don't keep prepared statements
        connect_args={"prepare_threshold": None},
    )


class PostgresListingStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def reported_prices(self) -> dict[str, int | None]:
        with Session(self._engine) as session:
            rows = session.execute(select(ListingRow.id, ListingRow.reported_price))
            return {id: price for id, price in rows}

    def save(self, listings: Iterable[Listing]) -> None:
        by_id = {listing.id: listing for listing in listings}
        now = datetime.now(UTC)

        with Session(self._engine) as session, session.begin():
            found = session.scalars(select(ListingRow).where(ListingRow.id.in_(by_id)))
            rows = {row.id: row for row in found}

            for listing in by_id.values():
                row = rows.get(listing.id)
                if row is None:
                    row = ListingRow(id=listing.id, first_seen_at=now)
                    session.add(row)
                if listing.price is not None and listing.price != row.price:
                    row.price = listing.price
                    row.prices.add(PriceRow(price=listing.price, seen_at=now))
                if row.reported_price is None:
                    row.reported_price = listing.price
                row.source = listing.source
                row.title = listing.title
                row.url = listing.url
                row.location = listing.location
                row.municipality = listing.municipality
                row.details = listing.details
                if listing.area is not None:
                    row.area = listing.area
                row.last_seen_at = now

    def find_recent(self) -> list[StoredListing]:
        query = select(ListingRow).where(
            ListingRow.price.is_not(None),
            ListingRow.last_seen_at >= datetime.now(UTC) - RECENT,
        )
        with Session(self._engine) as session:
            return [to_listing(row) for row in session.scalars(query)]

    def search(self, search: ListingSearch) -> list[StoredListing]:
        # compared with the last check of the same site, in case one of them is down
        other = aliased(ListingRow)
        last_check = (
            select(func.max(other.last_seen_at))
            .where(other.source == ListingRow.source)
            .scalar_subquery()
        )
        query = select(ListingRow).where(ListingRow.last_seen_at >= last_check - STILL_LISTED)
        if search.municipality is not None:
            query = query.where(ListingRow.municipality == search.municipality)
        if search.source is not None:
            query = query.where(ListingRow.source == search.source)
        if search.min_price is not None:
            query = query.where(ListingRow.price >= search.min_price)
        if search.max_price is not None:
            query = query.where(ListingRow.price <= search.max_price)
        if search.min_area is not None:
            query = query.where(ListingRow.area >= search.min_area)
        if search.max_area is not None:
            query = query.where(ListingRow.area <= search.max_area)
        with Session(self._engine) as session:
            return [to_listing(row) for row in session.scalars(query)]

    def get(self, listing_id: str) -> StoredListing | None:
        with Session(self._engine) as session:
            row = session.get(ListingRow, listing_id)
            return to_listing(row) if row else None

    def price_history(self, listing_id: str) -> list[PricePoint]:
        query = select(PriceRow).where(PriceRow.listing_id == listing_id).order_by(PriceRow.id)
        with Session(self._engine) as session:
            return [
                PricePoint(price=row.price, seen_at=row.seen_at) for row in session.scalars(query)
            ]

    def mark_reported(self, listing: Listing) -> None:
        with Session(self._engine) as session, session.begin():
            session.execute(
                update(ListingRow)
                .where(ListingRow.id == listing.id)
                .values(reported_price=listing.price)
            )


def to_listing(row: ListingRow) -> StoredListing:
    return StoredListing(
        id=row.id,
        source=row.source,
        title=row.title,
        url=row.url,
        location=row.location,
        municipality=row.municipality,
        price=row.price,
        area=row.area,
        details=row.details,
        first_seen_at=row.first_seen_at,
        last_seen_at=row.last_seen_at,
    )
