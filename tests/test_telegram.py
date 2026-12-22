import pytest
import requests

from halooglasi_notifier.notifiers import TelegramNotifier


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = ""

    def json(self):
        return {"parameters": {"retry_after": 1}}


@pytest.fixture
def telegram(monkeypatch):
    def fake_api(*statuses):
        replies = [FakeResponse(status) for status in statuses]
        calls = []

        def post(url, json, timeout):
            calls.append((url, json))
            return replies.pop(0)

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


def test_resends_after_rate_limit(telegram, make_listing):
    calls = telegram(429, 200)

    TelegramNotifier("token", "42").notify_listing(make_listing())

    assert len(calls) == 2
    assert calls[0] == calls[1]
