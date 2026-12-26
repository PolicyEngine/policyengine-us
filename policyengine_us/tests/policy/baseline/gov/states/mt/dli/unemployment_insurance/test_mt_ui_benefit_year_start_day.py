"""Montana reads the claim's start day as plain numbers, whatever the array's type.

Core keeps an ndarray subclass that is given as input, and YAML cases can't enter one.
"""

import numpy as np
import pytest
from policyengine_core.periods import period as make_period

from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    continues_last_years_claim,
    read_at_claim_start,
)


def claim_starts(days):
    # In place of parameters, read each person's date itself.
    return read_at_claim_start(
        lambda variable, period: days,
        make_period(2027),
        lambda date: date,
        lambda date: date,
    ).tolist()


def test_a_masked_array_without_a_masked_day_reads_as_plain_days():
    days = np.array([-208, 3], dtype=np.int32)
    expected = ["2026-06-07", "2027-01-03"]
    assert claim_starts(days) == expected
    assert claim_starts(np.ma.masked_array(days, mask=False)) == expected


def test_a_masked_day_is_refused():
    days = np.ma.masked_array(np.array([-208, 3], dtype=np.int32), mask=[False, True])
    with pytest.raises(ValueError):
        claim_starts(days)


@pytest.mark.parametrize(
    ("year", "day", "last_years_day", "same_claim"),
    [
        # June 14, 2026, written as a day of 2026 and as a day before 2027.
        (2027, -201, 165, True),
        # Blank reads as January 1, 2026.
        (2027, -201, 0, True),
        # June 15, 2025 is 52 weeks before June 14, 2026. June 16 is a day less.
        (2027, -201, -200, False),
        (2027, -201, -199, True),
        # A claim that begins in 2027 paid nothing before.
        (2027, 3, 165, False),
        (2027, 0, 165, False),
        # The model can't calculate 2014.
        (2015, -208, 158, False),
    ],
)
def test_start_days_less_than_52_weeks_apart_are_one_claim(
    year, day, last_years_day, same_claim
):
    days = {year: day, year - 1: last_years_day}

    def person(variable, period):
        return np.array([days[period.start.year]], dtype=np.int32)

    assert continues_last_years_claim(person, make_period(year)).tolist() == [
        same_claim
    ]
