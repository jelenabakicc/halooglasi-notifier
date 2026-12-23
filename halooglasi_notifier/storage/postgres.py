from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Engine, create_engine, make_url, select, update
from sqlalchemy.orm import Session

from ..models import Listing
from .tables import ListingRow, PriceRow

RECENT = timedelta(days=90)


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

    def find_recent(self, municipality: str, min_area: Decimal, max_area: Decimal) -> list[Listing]:
        query = select(ListingRow).where(
            ListingRow.municipality == municipality,
            ListingRow.area.between(min_area, max_area),
            ListingRow.price.is_not(None),
            ListingRow.last_seen_at >= datetime.now(UTC) - RECENT,
        )
        with Session(self._engine) as session:
            return [
                Listing(
                    id=row.id,
                    source=row.source,
                    title=row.title,
                    url=row.url,
                    location=row.location,
                    municipality=row.municipality,
                    price=row.price,
                    area=row.area,
                    details=row.details,
                )
                for row in session.scalars(query)
            ]

    def mark_reported(self, listing: Listing) -> None:
        with Session(self._engine) as session, session.begin():
            session.execute(
                update(ListingRow)
                .where(ListingRow.id == listing.id)
                .values(reported_price=listing.price)
            )
