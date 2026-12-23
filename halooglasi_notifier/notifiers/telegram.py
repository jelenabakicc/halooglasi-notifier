import logging
import time
from collections.abc import Sequence
from html import escape

import requests

from ..deals import Deal
from ..models import Listing
from .base import NotificationError

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY = 5  # seconds
SAME_PRICE = 5  # percent, smaller differences don't matter


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str) -> None:
        self._url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self._chat_id = chat_id

    def notify_listing(self, listing: Listing, deal: Deal | None = None) -> None:
        self._send(format_listing(listing, f"🏠 Novi stan na {listing.source}!", deal))

    def notify_price_drop(self, listing: Listing, old_price: int, deal: Deal | None = None) -> None:
        heading = f"📉 Pala cena na {listing.source}!"
        self._send(format_listing(listing, heading, deal, old_price))

    def notify_started(
        self, sources: Sequence[str], tracked: int, excluded: int, locations: Sequence[str]
    ) -> None:
        self._send(
            f"✅ Monitor stanova pokrenut!\n"
            f"Pratim {tracked} oglasa ({' + '.join(sources)}), "
            f"isključeno {excluded} "
            f"({', '.join(name.capitalize() for name in locations)}).\n"
            f"Dobićeš obaveštenje čim se pojavi novi stan."
        )

    def _send(self, text: str) -> None:
        payload = {
            "chat_id": self._chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        }
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                resp = requests.post(self._url, json=payload, timeout=15)
                if resp.status_code != 429:
                    break
                retry_after = resp.json().get("parameters", {}).get("retry_after", 5)
            except requests.RequestException as error:
                if isinstance(error, requests.ConnectionError) and attempt < MAX_ATTEMPTS:
                    log.warning("Can't reach Telegram, trying again …")
                    time.sleep(RETRY_DELAY)
                    continue
                # the original message contains the URL with the bot token
                raise NotificationError(f"Telegram: {type(error).__name__}") from None
            log.warning("Telegram rate limit hit, waiting %ss …", retry_after)
            time.sleep(retry_after + 1)
        if not resp.ok:
            raise NotificationError(f"Telegram: {resp.text}")


def format_deal(deal: Deal) -> str:
    if deal.difference <= -SAME_PRICE:
        text = f"👍 {-deal.difference}% jeftinije od sličnih stanova"
    elif deal.difference >= SAME_PRICE:
        text = f"👎 {deal.difference}% skuplje od sličnih stanova"
    else:
        text = "👌 Cena kao kod sličnih stanova"
    return f"{text} ({escape(deal.municipality)}, oglasa: {deal.compared})"


def format_listing(
    listing: Listing, heading: str, deal: Deal | None = None, old_price: int | None = None
) -> str:
    price = f"{listing.price} €" if listing.price is not None else "N/A"
    if old_price and listing.price is not None:
        percent = round((old_price - listing.price) / old_price * 100)
        price = f"<s>{old_price} €</s> → {price} (-{percent}%)"
    if listing.price_per_m2 is not None:
        price += f" · {listing.price_per_m2:.1f} €/m²".replace(".", ",")
    size = [f"{listing.area.normalize():f} m²"] if listing.area is not None else []
    if listing.details:
        size.append(listing.details)
    lines = [
        f"<b>{heading}</b>",
        "",
        f"<b>{escape(listing.title)}</b>",
        f"📍 {escape(listing.location)}",
        f"💰 {price}",
        *([format_deal(deal)] if deal else []),
        f"📐 {escape(', '.join(size) or 'N/A')}",
    ]
    if listing.published:
        lines.append(f"📅 {listing.published}")
    lines.append("")
    lines.append(f'🔗 <a href="{escape(listing.url)}">Pogledaj oglas</a>')
    return "\n".join(lines)
