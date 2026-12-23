import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from halooglasi_notifier.storage import PostgresListingStore, connect
from halooglasi_notifier.storage.tables import ListingRow, PriceRow

URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module")
def alembic():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", URL)
        config = Config(toml_file="pyproject.toml")
        command.upgrade(config, "head")
        yield config
        command.downgrade(config, "base")


@pytest.fixture
def engine(alembic):
    engine = connect(URL)
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE listings, price_history"))
    yield engine
    engine.dispose()


def test_migrations_match_models(alembic):
    command.check(alembic)


def test_saves_listings(engine, make_listing):
    store = PostgresListingStore(engine)

    store.save([make_listing("halo:1", area=Decimal("40.1")), make_listing("halo:2", price=None)])

    assert store.reported_prices() == {"halo:1": 500, "halo:2": None}
    with Session(engine) as session:
        row = session.get(ListingRow, "halo:1")
        assert (row.title, row.price, row.area) == ("Dvosoban stan", 500, Decimal("40.1"))


def test_reported_price_changes_only_when_marked(engine, make_listing):
    store = PostgresListingStore(engine)
    cheaper = make_listing("halo:1", price=450)

    store.save([make_listing("halo:1", price=500), make_listing("halo:2", price=300)])
    store.save([cheaper])
    assert store.reported_prices()["halo:1"] == 500

    store.mark_reported(cheaper)
    assert store.reported_prices() == {"halo:1": 450, "halo:2": 300}


def test_records_only_price_changes(engine, make_listing):
    store = PostgresListingStore(engine)

    for price in (500, 500, None, 450):
        store.save([make_listing("halo:1", price=price)])

    with Session(engine) as session:
        history = session.scalars(select(PriceRow.price).order_by(PriceRow.id)).all()
        row = session.get(ListingRow, "halo:1")
        assert history == [500, 450]
        assert row.price == 450
        assert row.first_seen_at < row.last_seen_at


def test_finds_recent_listings_of_similar_size(engine, make_listing):
    store = PostgresListingStore(engine)
    match = make_listing("halo:match", area=Decimal("50.5"))
    store.save(
        [
            match,
            make_listing("halo:big", area=Decimal(80)),
            make_listing("halo:elsewhere", municipality="Zemun"),
            make_listing("halo:no-price", price=None),
            make_listing("halo:old"),
        ]
    )
    with Session(engine) as session, session.begin():
        long_ago = datetime.now(UTC) - timedelta(days=100)
        session.execute(
            update(ListingRow).where(ListingRow.id == "halo:old").values(last_seen_at=long_ago)
        )

    [found] = store.find_recent("Vračar", Decimal(40), Decimal(60))

    assert (found.id, found.price, found.area) == (match.id, match.price, match.area)
