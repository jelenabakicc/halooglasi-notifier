from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import Engine, create_engine, make_url, select
from sqlalchemy.orm import Session

from ..models import Listing
from .tables import ListingRow, PriceRow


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

    def known_ids(self) -> set[str]:
        with Session(self._engine) as session:
            return set(session.scalars(select(ListingRow.id)))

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
                row.source = listing.source
                row.title = listing.title
                row.url = listing.url
                row.location = listing.location
                row.details = listing.details
                if listing.area is not None:
                    row.area = listing.area
                row.last_seen_at = now
