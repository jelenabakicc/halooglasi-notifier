import re

from bs4 import BeautifulSoup, Tag

from ..models import Listing
from .base import PagedSource

BASE_URL = "https://www.4zida.rs"
LISTING_PATH_RE = re.compile(r"/izdavanje-stanova/.*/([a-f0-9]{24})$")


class CetiriZidaSource(PagedSource):
    name = "4zida"
    search_url = (
        f"{BASE_URL}/izdavanje-stanova/beograd/do-550-evra"
        "?sortiranje=najnoviji&vece_od=40m2&terasa=da&strana={page}"
    )
    page_delay = (1, 3)

    def find_cards(self, soup: BeautifulSoup) -> list[Tag]:
        return list(soup.select('div[test-data="ad-search-card"]'))

    def parse_card(self, card: Tag) -> Listing | None:
        link = card.find("a", href=LISTING_PATH_RE)
        if not link:
            return None
        href = str(link["href"])
        match = LISTING_PATH_RE.search(href)
        if not match:
            return None

        title_el = card.select_one("p.truncate.font-medium")
        location_el = card.select_one("p.line-clamp-2")
        price_el = card.select_one("p.bg-spotlight.font-bold")

        return Listing(
            id=f"4zida:{match.group(1)}",
            source=self.name,
            title=title_el.get_text(strip=True) if title_el else "—",
            url=BASE_URL + href,
            location=location_el.get_text(strip=True) if location_el else "—",
            price=price_el.get_text(strip=True) if price_el else "N/A",
            sqm=self._features(card) or "—",
            date="—",
        )

    @staticmethod
    def _features(card: Tag) -> str:
        for link in card.find_all("a", href=True):
            text = link.get_text(strip=True)
            if "sobe" in text or "soba" in text or "namešten" in text.lower():
                return text
        return ""
