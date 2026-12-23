import logging
import random
import re
import time
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Final, Protocol

from curl_cffi import requests as cffi_requests
from curl_cffi.requests.exceptions import RequestException

from ..models import Listing

log = logging.getLogger(__name__)

Session = cffi_requests.Session[cffi_requests.Response]

BROWSER: Final = "chrome120"  # plain requests get a 403
REQUEST_TIMEOUT = 30  # seconds
MAX_ATTEMPTS = 3
MAX_PAGES = 50


def parse_number(text: str) -> Decimal | None:
    """Reads Serbian number format, e.g. "1.200,50 €"."""
    match = re.search(r"\d[\d.]*(,\d+)?", text)
    if not match:
        return None
    return Decimal(match.group().replace(".", "").replace(",", "."))


def place_names(location: str) -> list[str]:
    """Splits "Beograd, Opština Zemun, Altina" into ["Zemun", "Altina"]."""
    parts = re.sub(r"\bopština\b", "", location, flags=re.IGNORECASE).split(",")
    names = [part.strip().title() for part in parts]
    return [name for name in names if name and name != "Beograd"]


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
            found = self.parse_page(html)
            if not found:
                break
            listings.extend(found)
            time.sleep(random.uniform(*self.page_delay))
        else:
            log.warning("%s: stopped after %d pages.", self.name, MAX_PAGES)

        log.info("%s: found %d listings across %d page(s).", self.name, len(listings), page)
        return listings

    def open_session(self) -> Session:
        return Session(impersonate=BROWSER)

    def fetch_page(self, session: Session, url: str) -> str:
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
    def parse_page(self, html: str) -> list[Listing]: ...
