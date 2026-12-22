import logging
import random
import time
from abc import ABC, abstractmethod
from typing import Protocol

from bs4 import BeautifulSoup, Tag
from curl_cffi import requests as cffi_requests
from curl_cffi.requests.exceptions import RequestException

from ..models import Listing

log = logging.getLogger(__name__)

BROWSER = "chrome120"  # plain requests get a 403
REQUEST_TIMEOUT = 30  # seconds
MAX_ATTEMPTS = 3
MAX_PAGES = 50


class ListingSource(Protocol):
    name: str
    prefix: str  # what its listing ids start with

    def fetch(self) -> list[Listing]: ...


class PagedSource(ABC):
    """Reads result pages until it hits an empty one."""

    name: str
    prefix: str
    search_url: str  # with a {page} placeholder
    page_delay: tuple[float, float]  # min/max seconds

    def fetch(self) -> list[Listing]:
        session = self.open_session()
        listings: list[Listing] = []

        for page in range(1, MAX_PAGES + 1):
            log.info("Fetching %s page %d …", self.name, page)
            html = self.fetch_page(session, self.search_url.format(page=page))
            cards = self.find_cards(BeautifulSoup(html, "html.parser"))
            if not cards:
                break
            listings.extend(
                listing for card in cards if (listing := self.parse_card(card))
            )
            time.sleep(random.uniform(*self.page_delay))
        else:
            log.warning("%s: stopped after %d pages.", self.name, MAX_PAGES)

        log.info("%s: found %d listings across %d page(s).", self.name, len(listings), page)
        return listings

    def open_session(self) -> cffi_requests.Session:
        return cffi_requests.Session(impersonate=BROWSER)

    def fetch_page(self, session: cffi_requests.Session, url: str) -> str:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                resp = session.get(url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                return resp.text
            except RequestException as error:
                if attempt == MAX_ATTEMPTS:
                    raise
                wait = attempt * 15 + random.uniform(5, 10)
                log.warning("%s: %s, retrying in %.0fs …", self.name, error, wait)
                time.sleep(wait)
        raise AssertionError("unreachable")

    @abstractmethod
    def find_cards(self, soup: BeautifulSoup) -> list[Tag]: ...

    @abstractmethod
    def parse_card(self, card: Tag) -> Listing | None: ...
