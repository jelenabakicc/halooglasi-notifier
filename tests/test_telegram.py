import pytest
import requests

from halooglasi_notifier.deals import Deal
from halooglasi_notifier.notifiers import NotificationError, TelegramNotifier

OFFLINE = requests.ConnectionError("failed: /bottoken/sendMessage")


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = ""

    def json(self):
        return {"parameters": {"retry_after": 1}}


@pytest.fixture
def telegram(monkeypatch):
    def fake_api(*replies):
        replies = list(replies)
        calls = []

        def post(url, json, timeout):
            calls.append((url, json))
            reply = replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return FakeResponse(reply)

        monkeypatch.setattr(requests, "post", post)
        return calls

    return fake_api


def test_sends_listing_details(telegram, make_listing):
    calls = telegram(200)

    TelegramNotifier("token", "42").notify_listing(make_listing())

    [(url, payload)] = calls
    assert url == "https://api.telegram.org/bottoken/sendMessage"
    assert payload["chat_id"] == "42"
    for detail in ("Dvosoban stan", "Vračar", "500 €", "45 m²", "https://example.com/1"):
        assert detail in payload["text"]


def test_price_drop_message(telegram, make_listing):
    calls = telegram(200)

    TelegramNotifier("token", "42").notify_price_drop(make_listing(price=500), old_price=550)

    text = calls[0][1]["text"]
    assert "Pala cena na Halo Oglasi" in text
    assert "<s>550 €</s> → 500 € (-9%)" in text


@pytest.mark.parametrize(
    "difference, line",
    [
        (-15, "👍 15% jeftinije od sličnih stanova (Vračar, oglasa: 12)"),
        (3, "👌 Cena kao kod sličnih stanova (Vračar, oglasa: 12)"),
        (20, "👎 20% skuplje od sličnih stanova (Vračar, oglasa: 12)"),
    ],
)
def test_shows_how_good_the_price_is(telegram, make_listing, difference, line):
    calls = telegram(200)
    deal = Deal(difference=difference, municipality="Vračar", compared=12)

    TelegramNotifier("token", "42").notify_listing(make_listing(), deal)

    assert f"💰 500 € · 11,1 €/m²\n{line}\n" in calls[0][1]["text"]


def test_missing_price_and_size(telegram, make_listing):
    calls = telegram(200)

    TelegramNotifier("token", "42").notify_listing(make_listing(price=None, area=None))

    text = calls[0][1]["text"]
    assert "💰 N/A" in text
    assert "📐 N/A" in text


@pytest.mark.parametrize("failure", [429, OFFLINE], ids=["rate limited", "offline"])
def test_resends_after_temporary_failure(telegram, make_listing, failure):
    calls = telegram(failure, 200)

    TelegramNotifier("token", "42").notify_listing(make_listing())

    assert len(calls) == 2
    assert calls[0] == calls[1]


def test_escapes_html_in_listing(telegram, make_listing):
    calls = telegram(200)

    TelegramNotifier("token", "42").notify_listing(
        make_listing(title="Stan <45m2 & terasa", url="https://example.com/?a=1&b=2")
    )

    text = calls[0][1]["text"]
    assert "<b>Stan &lt;45m2 &amp; terasa</b>" in text
    assert 'href="https://example.com/?a=1&amp;b=2"' in text


@pytest.mark.parametrize(
    "replies",
    [(400,), (429, 429, 429), (OFFLINE, OFFLINE, OFFLINE)],
    ids=["rejected", "rate limited", "offline"],
)
def test_failed_sending_raises_without_leaking_token(telegram, make_listing, replies):
    telegram(*replies)

    with pytest.raises(NotificationError) as error:
        TelegramNotifier("token", "42").notify_listing(make_listing())

    assert "bottoken" not in str(error.value)
