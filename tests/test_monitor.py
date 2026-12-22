import pytest

from halooglasi_notifier.filters import LocationFilter
from halooglasi_notifier.service import ListingMonitor
from halooglasi_notifier.storage import JsonSeenStore


class FakeSource:
    name = "fake"

    def __init__(self, *listings):
        self.listings = list(listings)

    def fetch(self):
        return self.listings


class BrokenSource:
    name = "broken"

    def fetch(self):
        raise ConnectionError("site is down")


class FakeNotifier:
    def __init__(self):
        self.sent = []
        self.started = []

    def notify_listing(self, listing):
        self.sent.append(listing.id)

    def notify_started(self, sources, tracked, excluded, locations):
        self.started.append((tracked, excluded))


@pytest.fixture
def store(tmp_path):
    return JsonSeenStore(tmp_path / "seen.json")


@pytest.fixture
def notifier():
    return FakeNotifier()


def check(store, notifier, *sources):
    ListingMonitor(sources, store, notifier, LocationFilter(["ledine"])).check()


def test_first_run_only_remembers_listings(store, notifier, make_listing):
    source = FakeSource(make_listing("1"), make_listing("2", location="Ledine"))

    check(store, notifier, source)

    assert notifier.sent == []
    assert notifier.started == [(1, 1)]
    assert store.load() == {"1", "2"}


def test_new_listing_is_sent_once(store, notifier, make_listing):
    store.save({"1"})
    # same ad twice, as when it moves to the next page while we're reading
    source = FakeSource(make_listing("1"), make_listing("2"), make_listing("2"))

    check(store, notifier, source)
    check(store, notifier, source)

    assert notifier.sent == ["2"]
    assert store.load() == {"1", "2"}


def test_excluded_location_is_not_sent(store, notifier, make_listing):
    store.save({"1"})

    check(store, notifier, FakeSource(make_listing("2", location="Beograd, Ledine")))

    assert notifier.sent == []


def test_other_sources_work_when_one_is_down(store, notifier, make_listing):
    store.save({"1"})

    check(store, notifier, BrokenSource(), FakeSource(make_listing("2")))

    assert notifier.sent == ["2"]
