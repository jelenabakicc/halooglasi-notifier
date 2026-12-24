from decimal import Decimal
from pathlib import Path

import pytest
from curl_cffi.requests.exceptions import HTTPError, Timeout

from halooglasi_notifier.sources import CetiriZidaSource, HaloOglasiSource
from halooglasi_notifier.sources.base import MAX_PAGES, parse_number, place_names

FIXTURES = Path(__file__).parent / "fixtures"
HALO_PAGE = (FIXTURES / "halo_oglasi.html").read_text(encoding="utf-8")
ZIDA_PAGE = (FIXTURES / "cetiri_zida.html").read_text(encoding="utf-8")


class FakeResponse:
    def __init__(self, text="", status_code=200):
        self.text = text
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.urls = []

    def get(self, url, timeout):
        self.urls.append(url)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_halo_oglasi_parsing():
    # the page also has a banner and a hidden list, both should be skipped
    first, last = HaloOglasiSource().parse_page(HALO_PAGE)

    assert first.id == "halo:5425647788274"
    assert first.title == "KOMPLETNO nov, LUX stan,dvosoban,45m2-Nova Altina"
    assert first.url.startswith("https://www.halooglasi.com/nekretnine/")
    assert first.location == "Beograd, Opština Zemun, Altina, Ugrinovački put"
    assert first.municipality == "Zemun"
    assert first.price == 500
    assert first.area == 45
    assert first.published == "22.12.2026."
    assert last.id == "halo:5425646101740"


def test_4zida_skips_empty_details():
    page = ZIDA_PAGE.replace("TA peć", "")

    assert "Namešteno, Useljivo" in CetiriZidaSource().parse_page(page)[0].details


def test_4zida_parsing():
    first, last = CetiriZidaSource().parse_page(ZIDA_PAGE)

    assert first.id == "4zida:6b2a6dddd1d21d9ebf069fbf"
    assert first.title == "Ivankovačka"
    assert first.url.startswith("https://www.4zida.rs/izdavanje-stanova/")
    assert first.location == "Poštanska Štedionica, Palilula opština, Beograd"
    assert first.municipality == "Palilula"
    assert first.price == 500
    assert first.area == 56
    assert first.details == "3 sobe, prizemlje/1 sprat, Namešteno, TA peć, Useljivo"
    assert last.id == "4zida:6b29a8d1bb0a8a3edb0ad9a9"


@pytest.mark.parametrize(
    "text, number",
    [("500 €", 500), ("1.200 €", 1200), ("40,10 m2", Decimal("40.1")), ("Po dogovoru", None)],
)
def test_parse_number(text, number):
    assert parse_number(text) == number


@pytest.mark.parametrize(
    "location, names",
    [
        ("Beograd, Opština Savski venac, Senjak", ["Savski Venac", "Senjak"]),
        ("Blok 22, Novi Beograd, Beograd", ["Blok 22", "Novi Beograd"]),
        ("", []),
    ],
)
def test_place_names(location, names):
    assert place_names(location) == names


@pytest.mark.parametrize(
    "source, page",
    [(HaloOglasiSource(), HALO_PAGE), (CetiriZidaSource(), ZIDA_PAGE)],
    ids=["halo", "4zida"],
)
def test_reads_pages_until_an_empty_one(monkeypatch, source, page):
    session = FakeSession([FakeResponse(page), FakeResponse(page), FakeResponse()])
    monkeypatch.setattr(source, "open_session", lambda: session)

    listings = source.fetch()

    assert len(listings) == 4
    assert session.urls == [source.search_url.format(page=n) for n in (1, 2, 3)]


def test_stops_when_pages_never_end(monkeypatch):
    source = CetiriZidaSource()
    session = FakeSession([FakeResponse(ZIDA_PAGE)] * (MAX_PAGES + 1))
    monkeypatch.setattr(source, "open_session", lambda: session)

    source.fetch()

    assert len(session.urls) == MAX_PAGES


@pytest.mark.parametrize("source", [HaloOglasiSource(), CetiriZidaSource()], ids=["halo", "4zida"])
def test_retries_failed_pages(source):
    session = FakeSession([FakeResponse(status_code=403), Timeout("slow"), FakeResponse("ok")])

    assert source.fetch_page(session, "https://example.com") == "ok"


def test_gives_up_when_page_keeps_failing():
    session = FakeSession([FakeResponse(status_code=403)] * 3)

    with pytest.raises(HTTPError):
        HaloOglasiSource().fetch_page(session, "https://example.com")
