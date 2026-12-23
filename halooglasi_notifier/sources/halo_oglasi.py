import logging
import random
import time

from bs4 import BeautifulSoup, Tag
from curl_cffi.requests.exceptions import RequestException

from ..models import Listing
from .base import REQUEST_TIMEOUT, PagedSource, Session, parse_number, place_names

log = logging.getLogger(__name__)

BASE_URL = "https://www.halooglasi.com"


class HaloOglasiSource(PagedSource):
    name = "Halo Oglasi"
    prefix = "halo"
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

    def open_session(self) -> Session:
        session = super().open_session()
        # homepage sets the cookies
        log.info("%s: opening homepage …", self.name)
        try:
            session.get(f"{BASE_URL}/", timeout=REQUEST_TIMEOUT)
        except RequestException as error:
            log.warning("%s: homepage failed, continuing without cookies: %s", self.name, error)
        time.sleep(random.uniform(2, 4))
        return session

    def parse_page(self, html: str) -> list[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        # there is also a hidden list for the map view
        cards = soup.select("#ad-list-2 div.product-item.product-list-item")
        return [listing for card in cards if (listing := self._parse_card(card))]

    def _parse_card(self, card: Tag) -> Listing | None:
        title_el = card.select_one("h3.product-title a")
        if not title_el:
            return None
        url = str(title_el.get("href", ""))
        if url and not url.startswith("http"):
            url = BASE_URL + url

        places = [li.get_text(strip=True) for li in card.select("ul.subtitle-places li")]
        location = ", ".join(places)
        price_el = card.select_one("div.central-feature span[data-value]")
        price = parse_number(price_el.get_text()) if price_el else None
        # first feature is the size
        area_el = card.select_one("ul.product-features li .value-wrapper")
        date_el = card.select_one("span.publish-date")

        return Listing(
            id=f"{self.prefix}:{card.get('data-id', '')}",
            source=self.name,
            title=title_el.get_text(strip=True),
            url=url,
            location=location,
            municipality=next(iter(place_names(location)), ""),
            price=int(price) if price is not None else None,
            area=parse_number(area_el.get_text()) if area_el else None,
            published=date_el.get_text(strip=True) if date_el else "",
        )
