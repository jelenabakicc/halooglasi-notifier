from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from halooglasi_notifier.api import create_app
from halooglasi_notifier.models import PricePoint, StoredListing

NOW = datetime(2026, 12, 23, 12, tzinfo=UTC)


class FakeCatalog:
    def __init__(self, listings):
        self.listings = {listing.id: listing for listing in listings}
        self.searched = None

    def search(self, search):
        self.searched = search
        return list(self.listings.values())

    def find_recent(self):
        return list(self.listings.values())

    def get(self, listing_id):
        return self.listings.get(listing_id)

    def price_history(self, listing_id):
        return [PricePoint(price=550, seen_at=NOW), PricePoint(price=500, seen_at=NOW)]


@pytest.fixture
def catalog(make_listing):
    def stored(id, hour=0, **fields):
        listing = make_listing(id, **({"area": Decimal(50)} | fields))
        seen = NOW.replace(hour=hour)
        return StoredListing(**listing.model_dump(), first_seen_at=seen, last_seen_at=NOW)

    return FakeCatalog(
        [
            *(stored(f"halo:{n}") for n in range(8)),
            stored("halo:cheap", price=400, hour=1),
            stored("halo:no-price", price=None, hour=2),
            stored("halo:small", price=300, area=Decimal(20), municipality="Zemun", hour=3),
            stored("halo:excluded", price=100, location="Beograd, Ledine", hour=4),
        ]
    )


@pytest.fixture
def client(catalog):
    return TestClient(create_app(catalog))


def test_lists_newest_first_in_pages(client):
    page = client.get("/api/listings", params={"limit": 2, "offset": 1}).json()

    assert page["total"] == 11  # without the excluded location
    assert [item["id"] for item in page["items"]] == ["halo:no-price", "halo:cheap"]
    cheap = page["items"][1]
    assert (cheap["price"], cheap["area"], cheap["price_per_m2"]) == (400, 50.0, 8.0)
    assert cheap["deal"] == {"difference": -20, "municipality": "Vračar", "compared": 8}


@pytest.mark.parametrize(
    "sort, first",
    [("price", "halo:small"), ("price_per_m2", "halo:cheap"), ("deal", "halo:cheap")],
)
def test_sorting_puts_missing_values_last(client, sort, first):
    items = client.get("/api/listings", params={"sort": sort}).json()["items"]

    assert items[0]["id"] == first
    if sort != "deal":
        assert items[-1]["id"] == "halo:no-price"
    else:
        assert items[-1]["deal"] is None


def test_passes_filters_to_the_search(client, catalog):
    client.get("/api/listings", params={"municipality": "Vračar", "max_price": 450})

    assert (catalog.searched.municipality, catalog.searched.max_price) == ("Vračar", 450)


@pytest.mark.parametrize("params", [{"limit": 0}, {"sort": "color"}, {"max_prise": 400}])
def test_rejects_invalid_parameters(client, params):
    assert client.get("/api/listings", params=params).status_code == 422


def test_listing_details(client):
    listing = client.get("/api/listings/halo:cheap").json()

    assert listing["deal"]["difference"] == -20
    assert [point["price"] for point in listing["price_history"]] == [550, 500]
    assert client.get("/api/listings/halo:missing").status_code == 404


def test_municipalities(client):
    assert client.get("/api/municipalities").json() == [
        {"name": "Vračar", "listings": 10},
        {"name": "Zemun", "listings": 1},
    ]


def test_serves_the_web_page_next_to_the_api(client):
    page = client.get("/")

    assert page.status_code == 200
    for file in ("style.css", "app.js"):
        assert f'"{file}"' in page.text
        assert client.get(f"/{file}").status_code == 200
    assert client.get("/docs").status_code == 200
