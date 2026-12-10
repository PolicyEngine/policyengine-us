"""Property tests for the shared unemployment insurance benefit-year start.

State UI models read the amounts their law fixes for a whole benefit year at
the day unemployment_insurance_benefit_year_start_day gives. YAML tests cover
each state's boundary; these tests cover the date arithmetic and the lookup
for every day and year, without building the model.

Invariants:

1. Blank is January 1: days 0 and 1 (and any day below 1) give the period's
   first day, the instant an annual period reads.
2. Dates stay in the modeled year: a day after the year's last day gives
   December 31; days 1 to the year's length map one to one onto its dates.
3. Order: a later day never gives an earlier date.
4. Lookup (differential against a per-person loop): every person gets read()
   of the parameters at their own date, whether read() returns one value or
   one value per person, and each distinct date is looked up once.
"""

import datetime

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from policyengine_core.periods import period as make_period

from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_dates,
)

YEARS = st.integers(min_value=2015, max_value=2040)
DAYS = st.lists(st.integers(min_value=-400, max_value=800), min_size=1, max_size=40)


def _days_in_year(year):
    return 366 if datetime.date(year, 12, 31).timetuple().tm_yday == 366 else 365


@settings(max_examples=300, deadline=None)
@given(year=YEARS, days=DAYS)
def test_start_dates_stay_in_year_and_follow_the_day(year, days):
    period = make_period(year)
    dates = benefit_year_start_dates(np.array(days), period)
    first = datetime.date(year, 1, 1)
    last_day = _days_in_year(year)
    for day, date in zip(days, dates.tolist()):
        expected = first + datetime.timedelta(days=min(max(day, 1), last_day) - 1)
        assert date == expected
        assert date.year == year
    order = np.argsort(days, kind="stable")
    assert np.all(np.diff(dates[order].astype(int)) >= 0)


def test_blank_day_is_the_period_start():
    period = make_period(2026)
    dates = benefit_year_start_dates(np.array([0, 1, -5]), period)
    assert [str(date) for date in dates] == ["2026-01-01"] * 3
    assert str(dates[0]) == str(period.start)


class _Parameters:
    """Stand-in for a formula's parameters(): records each lookup."""

    def __init__(self):
        self.calls = []

    def __call__(self, instant):
        self.calls.append(instant)
        return datetime.date.fromisoformat(instant)


@settings(max_examples=300, deadline=None)
@given(year=YEARS, days=DAYS, per_person=st.booleans())
def test_lookup_matches_a_per_person_loop(year, days, per_person):
    period = make_period(year)
    dates = benefit_year_start_dates(np.array(days), period)
    parameters = _Parameters()
    weights = np.arange(1, len(days) + 1)

    def read(tree):
        # A scalar keyed to the date, or one value per person.
        value = tree.toordinal()
        return value * weights if per_person else value

    values = read_at_dates(dates, parameters, read)
    for index, date in enumerate(dates.tolist()):
        expected = date.toordinal() * (weights[index] if per_person else 1)
        assert values[index] == expected
    assert sorted(parameters.calls) == sorted({str(date) for date in dates})
