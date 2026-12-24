from decimal import Decimal

import pytest

from halooglasi_notifier.deals import Market, compare


@pytest.mark.parametrize("price, difference", [(400, -20), (500, 0), (600, 20)])
def test_compares_price_per_square_meter(make_listing, price, difference):
    # one absurd price shouldn't matter
    prices = [500] * 8 + [3]
    similar = [
        make_listing(f"halo:{n}", price=p, area=Decimal(50)) for n, p in enumerate(prices, 2)
    ]

    deal = compare(make_listing(price=price, area=Decimal(50)), similar)

    assert (deal.difference, deal.compared) == (difference, 9)


def test_no_rating_without_enough_similar_listings(make_listing):
    similar = [make_listing(f"halo:{n}") for n in range(2, 9)]

    # its own earlier entry doesn't count
    assert compare(make_listing("halo:1"), [*similar, make_listing("halo:1")]) is None


@pytest.mark.parametrize("price", [None, 3], ids=["no price", "typo"])
def test_no_rating_for_unusable_price(make_listing, price):
    similar = [make_listing(f"halo:{n}") for n in range(2, 12)]

    assert compare(make_listing(price=price), similar) is None


def test_compares_only_with_similar_size_in_same_municipality(make_listing):
    similar = [make_listing(f"halo:{n}") for n in range(2, 12)]
    big = [make_listing(f"halo:b{n}", area=Decimal(90)) for n in range(20)]
    elsewhere = [make_listing(f"halo:e{n}", municipality="Zemun", price=300) for n in range(20)]

    deal = Market([*similar, *big, *elsewhere]).rate(make_listing())

    assert (deal.difference, deal.compared) == (0, 10)
