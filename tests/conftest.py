import time

import pytest

from halooglasi_notifier.models import Listing


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda seconds: None)


@pytest.fixture
def make_listing():
    def make(id="halo:1", **fields):
        defaults = {
            "source": "Halo Oglasi",
            "title": "Dvosoban stan",
            "url": "https://example.com/1",
            "location": "Beograd, Opština Vračar",
            "price": "500 €",
            "sqm": "45 m²",
            "date": "22.12.2026.",
        }
        return Listing(id=id, **(defaults | fields))

    return make
