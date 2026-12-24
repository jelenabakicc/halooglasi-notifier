import re
from decimal import Decimal

from bs4 import BeautifulSoup, Tag

from ..models import Listing
from .base import PagedSource, parse_number, place_names

BASE_URL = "https://www.4zida.rs"
LISTING_PATH_RE = re.compile(r"/izdavanje-stanova/.*/([a-f0-9]{24})$")
# the size is not on the card, only in the JSON inside a script tag
AREA_RE = re.compile(r'\\"m2\\":([\d.]+)[^{}]*?\\"id\\":\\"([a-f0-9]{24})\\"')


class CetiriZidaSource(PagedSource):
    name = "4zida"
    prefix = "4zida"
    search_url = (
        f"{BASE_URL}/izdavanje-stanova/beograd/do-550-evra"
        "?sortiranje=najnoviji&vece_od=40m2&terasa=da&strana={page}"
    )
    page_delay = (1, 3)

    def parse_page(self, html: str) -> list[Listing]:
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select('div[test-data="ad-search-card"]')
        areas = {id: Decimal(area) for area, id in AREA_RE.findall(html)}
        return [listing for card in cards if (listing := self._parse_card(card, areas))]

    def _parse_card(self, card: Tag, areas: dict[str, Decimal]) -> Listing | None:
        link = card.find("a", href=LISTING_PATH_RE)
        if not link:
            return None
        href = str(link["href"])
        match = LISTING_PATH_RE.search(href)
        if not match:
            return None
        listing_id = match.group(1)

        title_el = card.select_one("p.truncate.font-medium")
        location_el = card.select_one("p.line-clamp-2")
        location = location_el.get_text(strip=True) if location_el else ""
        price_el = card.select_one("p.bg-spotlight.font-bold")
        price = parse_number(price_el.get_text()) if price_el else None
        # rooms, floor, heating...
        details = [
            tag.get_text(strip=True) for tag in card.select("span.rounded-full span.truncate")
        ]

        return Listing(
            id=f"{self.prefix}:{listing_id}",
            source=self.name,
            title=title_el.get_text(strip=True) if title_el else "—",
            url=BASE_URL + href,
            location=location or "—",
            municipality=next(reversed(place_names(location)), ""),
            price=int(price) if price is not None else None,
            area=areas.get(listing_id),
            details=", ".join(filter(None, details)),
        )
