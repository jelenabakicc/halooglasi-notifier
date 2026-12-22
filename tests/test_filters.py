import pytest

from halooglasi_notifier.config import EXCLUDED_LOCATIONS
from halooglasi_notifier.filters import LocationFilter


@pytest.mark.parametrize(
    "fields, excluded",
    [
        ({"location": "Beograd, Opština Novi Beograd, Ledine"}, True),
        ({"title": "Stan u centru, OBRENOVAC"}, True),
        ({"location": "Beograd, Čukarica, Lazarevacki drum"}, False),
    ],
)
def test_excluded_locations(make_listing, fields, excluded):
    assert LocationFilter(EXCLUDED_LOCATIONS).excludes(make_listing(**fields)) is excluded
