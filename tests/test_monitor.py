from threading import Barrier

import pytest

from halooglasi_notifier.filters import LocationFilter
from halooglasi_notifier.notifiers import NotificationError
from halooglasi_notifier.service import ListingMonitor


class FakeSource:
    def __init__(self, *listings, prefix="fake"):
        self.name = self.prefix = prefix
        self.listings = list(listings)

    def fetch(self):
        return self.listings


class BrokenSource:
    name = prefix = "broken"

    def fetch(self):
        raise ConnectionError("site is down")


class FakeStore:
    def __init__(self):
        self.listings = {}

        self.reported = {}

    def known_ids(self):
        return set(self.listings)

    def reported_prices(self):
        return dict(self.reported)

    def save(self, listings):
        for listing in listings:
            self.listings[listing.id] = listing
            self.reported.setdefault(listing.id, listing.price)

    def find_recent(self, municipality, min_area, max_area):
        return [
            listing
            for listing in self.listings.values()
            if listing.municipality == municipality and min_area <= listing.area <= max_area
        ]

    def mark_reported(self, listing):
        self.reported[listing.id] = listing.price


class FakeNotifier:
    def __init__(self):
        self.sent = []
        self.started = []
        self.drops = []
        self.deals = {}
        self.failing = False

    def notify_listing(self, listing, deal):
        if self.failing:
            raise NotificationError("telegram is down")
        self.sent.append(listing.id)
        self.deals[listing.id] = deal

    def notify_price_drop(self, listing, old_price, deal):
        if self.failing:
            raise NotificationError("telegram is down")
        self.drops.append((listing.id, old_price, listing.price))
        self.deals[listing.id] = deal

    def notify_started(self, sources, tracked, excluded, locations):
        if self.failing:
            raise NotificationError("telegram is down")
        self.started.append((sources, tracked, excluded))


@pytest.fixture
def store():
    return FakeStore()


@pytest.fixture
def notifier():
    return FakeNotifier()


def check(store, notifier, *sources):
    return ListingMonitor(sources, store, notifier, LocationFilter(["ledine"])).check()


def test_first_run_only_remembers_listings(store, notifier, make_listing):
    source = FakeSource(make_listing("fake:1"), make_listing("fake:2", location="Ledine"))

    check(store, notifier, source)

    assert notifier.sent == []
    assert notifier.started == [(["fake"], 1, 1)]
    assert store.known_ids() == {"fake:1", "fake:2"}


def test_failed_start_message_is_reported(store, notifier, make_listing):
    notifier.failing = True

    assert not check(store, notifier, FakeSource(make_listing("fake:1")))


def test_site_down_on_first_run_is_not_reported_as_new_later(store, notifier, make_listing):
    halo = FakeSource(make_listing("halo:1"), prefix="halo")
    zida = FakeSource(make_listing("4zida:1"), prefix="4zida")

    check(store, notifier, halo, BrokenSource())
    check(store, notifier, halo, zida)

    assert notifier.sent == []
    assert notifier.started == [(["halo"], 1, 0), (["4zida"], 1, 0)]
    assert store.known_ids() == {"halo:1", "4zida:1"}


def test_new_listing_is_sent_once(store, notifier, make_listing):
    store.save([make_listing("fake:1")])
    # same ad twice, as when it moves to the next page while we're reading
    source = FakeSource(*(make_listing(id) for id in ("fake:1", "fake:2", "fake:2")))

    assert check(store, notifier, source)
    assert check(store, notifier, source)

    assert notifier.sent == ["fake:2"]
    assert store.known_ids() == {"fake:1", "fake:2"}


def test_listing_is_sent_again_if_sending_failed(store, notifier, make_listing):
    store.save([make_listing("fake:1")])
    source = FakeSource(make_listing("fake:2"))

    notifier.failing = True
    assert not check(store, notifier, source)
    assert store.known_ids() == {"fake:1"}

    notifier.failing = False
    check(store, notifier, source)
    assert notifier.sent == ["fake:2"]


def test_excluded_location_is_not_sent(store, notifier, make_listing):
    store.save([make_listing("fake:1")])

    check(store, notifier, FakeSource(make_listing("fake:2", location="Beograd, Ledine")))

    assert notifier.sent == []
    assert "fake:2" in store.known_ids()


def test_price_of_known_listing_is_updated(store, notifier, make_listing):
    store.save([make_listing("fake:1", price=500)])

    check(store, notifier, FakeSource(make_listing("fake:1", price=450)))

    assert notifier.sent == []
    assert store.listings["fake:1"].price == 450


def test_price_drop_is_sent_once(store, notifier, make_listing):
    store.save([make_listing("fake:1", price=500)])

    # 490 is under 5%, but 475 is 5% below the price that was sent
    for price in (490, 475, 475, 500):
        check(store, notifier, FakeSource(make_listing("fake:1", price=price)))

    assert notifier.drops == [("fake:1", 500, 475)]
    assert notifier.sent == []


def test_price_drop_is_sent_again_if_sending_failed(store, notifier, make_listing):
    store.save([make_listing("fake:1", price=500)])
    source = FakeSource(make_listing("fake:1", price=400))

    notifier.failing = True
    assert not check(store, notifier, source)
    notifier.failing = False
    assert check(store, notifier, source)

    assert notifier.drops == [("fake:1", 500, 400)]


def test_price_drop_in_excluded_location_is_not_sent(store, notifier, make_listing):
    store.save([make_listing("fake:1", price=500)])

    check(store, notifier, FakeSource(make_listing("fake:1", price=400, location="Ledine")))

    assert notifier.drops == []


def test_other_sources_work_when_one_is_down(store, notifier, make_listing):
    store.save([make_listing("fake:1"), make_listing("broken:1")])

    assert not check(store, notifier, BrokenSource(), FakeSource(make_listing("fake:2")))

    assert notifier.sent == ["fake:2"]


def test_sites_are_read_at_the_same_time(store, notifier, make_listing):
    both_started = Barrier(2, timeout=2)

    class WaitingSource(FakeSource):
        def fetch(self):
            both_started.wait()  # fails if the other site isn't being read
            return super().fetch()

    halo = WaitingSource(make_listing("halo:1"), prefix="halo")
    zida = WaitingSource(make_listing("4zida:1"), prefix="4zida")

    assert check(store, notifier, halo, zida)
    assert store.known_ids() == {"halo:1", "4zida:1"}


def test_messages_include_comparison_with_similar_listings(store, notifier, make_listing):
    usual = [make_listing(f"fake:{n}", price=500) for n in range(8)]
    # cheap, but in an excluded location
    ledine = [make_listing(f"fake:l{n}", price=200, location="Ledine") for n in range(20)]
    store.save([*usual, *ledine])

    new = make_listing("fake:new", price=400)
    elsewhere = make_listing("fake:elsewhere", municipality="Grocka")
    cheaper = make_listing("fake:0", price=450)
    check(store, notifier, FakeSource(new, elsewhere, cheaper))

    assert notifier.deals["fake:new"].difference == -20
    assert notifier.deals["fake:new"].compared == 8
    assert notifier.deals["fake:elsewhere"] is None
    assert notifier.deals["fake:0"].difference == -10
