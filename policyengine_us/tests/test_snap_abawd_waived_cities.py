"""Check city names and dates before Core loads the waiver lists."""

from datetime import date

import pytest

from policyengine_us.tests.test_snap_abawd_waived_counties import ABAWD, load
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.snap_abawd_waived_city import (
    SnapAbawdWaivedCity,
)

CITY_FILES = sorted((ABAWD / "waived_cities").glob("*.yaml"))


def test_waived_city_files_are_found():
    assert {"mi", "nj"} <= {path.stem for path in CITY_FILES}


@pytest.mark.parametrize("path", CITY_FILES, ids=lambda path: path.stem)
def test_waived_city_lists(path):
    # The county test loader also rejects duplicate dates.
    values = load(path)["values"]
    dates = [date.fromisoformat(key) for key in values]
    assert dates == sorted(dates)
    assert path.stem == path.stem.lower()
    for cities in values.values():
        assert isinstance(cities, list)
        for city in cities:
            assert city in SnapAbawdWaivedCity.__members__
            assert city.endswith(f"_{path.stem.upper()}")
