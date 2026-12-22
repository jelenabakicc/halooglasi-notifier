import logging
import random
import time

from bs4 import BeautifulSoup, Tag
from curl_cffi import requests as cffi_requests

from ..models import Listing
from .base import REQUEST_TIMEOUT, PagedSource

log = logging.getLogger(__name__)

BASE_URL = "https://www.halooglasi.com"
MAX_ATTEMPTS = 3


class HaloOglasiSource(PagedSource):
    name = "Halo Oglasi"
    search_url = (
        f"{BASE_URL}/nekretnine/izdavanje-stanova/beograd"
        "?cena_d_to=550"
        "&cena_d_unit=4"
        "&kvadratura_d_from=40"
        "&kvadratura_d_unit=1"
        "&namestenost_id_l=562"  # namešteno
        "&dodatno_id_ls=12000001"  # odmah useljiv
        "&ostalo_id_ls=12100001%2C12100002"  # terasa, klima
        "&page={page}"
    )
    page_delay = (2, 5)

    def open_session(self) -> cffi_requests.Session:
        session = super().open_session()
        # homepage sets the cookies
        log.info("Establishing session via homepage …")
        session.get(f"{BASE_URL}/", timeout=REQUEST_TIMEOUT)
        time.sleep(random.uniform(2, 4))
        return session

    def fetch_page(self, session: cffi_requests.Session, url: str) -> str:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code != 403:
                break
            wait = attempt * 15 + random.uniform(5, 10)
            log.warning("Got 403 on attempt %d, retrying in %.0fs …", attempt, wait)
            time.sleep(wait)
        resp.raise_for_status()
        return resp.text

    def find_cards(self, soup: BeautifulSoup) -> list[Tag]:
        # there is also a hidden list for the map view
        container = soup.select_one("#ad-list-2")
        if container is None:
            return []
        return list(container.select("div.product-item.product-list-item"))

    def parse_card(self, card: Tag) -> Listing | None:
        title_el = card.select_one("h3.product-title a")
        if not title_el:
            return None
        url = str(title_el.get("href", ""))
        if url and not url.startswith("http"):
            url = BASE_URL + url

        places = [li.get_text(strip=True) for li in card.select("ul.subtitle-places li")]
        price_el = card.select_one("div.central-feature span[data-value]")
        date_el = card.select_one("span.publish-date")

        # first feature is the size
        sqm = "N/A"
        features = card.select("ul.product-features li .value-wrapper")
        if features:
            raw = features[0].get_text(strip=True)
            sqm = raw.replace("Kvadratura", "").replace("m2", "m²").strip()

        return Listing(
            id=f"halo:{card.get('data-id', '')}",
            source=self.name,
            title=title_el.get_text(strip=True),
            url=url,
            location=", ".join(places),
            price=price_el.get_text(strip=True) if price_el else "N/A",
            sqm=sqm,
            date=date_el.get_text(strip=True) if date_el else "N/A",
        )
