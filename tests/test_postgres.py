import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from halooglasi_notifier.api import create_app
from halooglasi_notifier.models import ListingSearch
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


@pytest.fixture
def seen(engine):
    def set_last_seen(listing_id, ago):
        with Session(engine) as session, session.begin():
            session.execute(
                update(ListingRow)
                .where(ListingRow.id == listing_id)
                .values(last_seen_at=datetime.now(UTC) - ago)
            )

    return set_last_seen


def test_recent_listings_have_a_price_and_are_not_old(engine, make_listing, seen):
    store = PostgresListingStore(engine)
    store.save(
        [make_listing("halo:1"), make_listing("halo:2", price=None), make_listing("halo:old")]
    )
    seen("halo:old", timedelta(days=100))

    assert [listing.id for listing in store.find_recent()] == ["halo:1"]


def test_search_returns_only_listings_still_on_the_site(engine, make_listing, seen):
    store = PostgresListingStore(engine)
    store.save(
        [
            make_listing("halo:1"),
            make_listing("halo:gone"),
            make_listing("4zida:1", source="4zida"),
        ]
    )
    seen("halo:gone", timedelta(hours=3))
    # this site has been down for days, so its last known ads still count
    seen("4zida:1", timedelta(days=3))

    assert {listing.id for listing in store.search(ListingSearch())} == {"halo:1", "4zida:1"}


@pytest.mark.parametrize(
    "search",
    [
        {"municipality": "Zemun"},
        {"source": "4zida"},
        {"max_price": 400},
        {"min_price": 600},
        {"max_area": 40},
        {"min_area": 60},
    ],
)
def test_search_filters(engine, make_listing, search):
    store = PostgresListingStore(engine)
    store.save(
        [
            make_listing("halo:1"),
            make_listing("halo:municipality", municipality="Zemun"),
            make_listing("halo:source", source="4zida"),
            make_listing("halo:max_price", price=400),
            make_listing("halo:min_price", price=600),
            make_listing("halo:max_area", area=Decimal(40)),
            make_listing("halo:min_area", area=Decimal(60)),
        ]
    )

    [found] = store.search(ListingSearch(**search))

    assert found.id == f"halo:{next(iter(search))}"


def test_get_and_price_history(engine, make_listing):
    store = PostgresListingStore(engine)
    for price in (500, 450):
        store.save([make_listing("halo:1", price=price)])

    assert store.get("halo:1").price == 450
    assert [point.price for point in store.price_history("halo:1")] == [500, 450]
    assert store.get("halo:missing") is None


@pytest.mark.parametrize("params", [{"municipality": "\0"}, {"max_price": 10**20}])
def test_api_rejects_values_the_database_cannot_take(engine, params):
    client = TestClient(create_app(PostgresListingStore(engine)))

    assert client.get("/api/listings", params=params).status_code == 422
