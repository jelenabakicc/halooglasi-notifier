from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric
from sqlalchemy.orm import DeclarativeBase, Mapped, WriteOnlyMapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ListingRow(Base):
    __tablename__ = "listings"

    id: Mapped[str] = mapped_column(primary_key=True)
    source: Mapped[str]
    title: Mapped[str]
    url: Mapped[str]
    location: Mapped[str]
    municipality: Mapped[str] = mapped_column(server_default="")
    details: Mapped[str]
    price: Mapped[int | None]
    reported_price: Mapped[int | None]  # last one the user was told about
    area: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    prices: WriteOnlyMapped["PriceRow"] = relationship()


class PriceRow(Base):
    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listings.id"), index=True)
    price: Mapped[int]
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
