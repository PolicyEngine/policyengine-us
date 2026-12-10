"""Property tests for the shared unemployment insurance benefit-year start.

State UI models read the amounts their law fixes for a whole benefit year at
the day unemployment_insurance_benefit_year_start_day gives. YAML tests cover
each state's boundary; these tests cover the date arithmetic and the lookup on
sampled days, years and populations, without building the model.

Invariants:

1. Blank is the period's first day: days 0 and 1 (and any day below 1, down
   to the smallest int32) give the period's first day, the instant an annual
   period reads. For a calendar year that is January 1.
2. Dates stay in the period: a day after the period's last day, up to the
   largest int32, gives its last day; days 1 to the period's length map one
   to one onto its dates. This holds for rolling years such as year:2026-02.
3. Order: a later day never gives an earlier date.
4. Lookup (differential against a per-person loop): every person gets read()
   of the parameters at their own date, whether read() returns one value or
   one value per person, of any dtype, and each distinct date is looked up
   once.
5. One date, one read: when everyone shares a date, the result is read()'s
   own value, so blank input gives exactly what parameters(period) gives.
6. A comparison made inside read() gives each person what a comparison of
   their float32 wages with their own date's threshold gives, whatever dates
   the rest of the population has.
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
MONTHS = st.integers(min_value=1, max_value=12)
DAYS = st.lists(st.integers(min_value=-400, max_value=800), min_size=1, max_size=40)
INT32 = np.iinfo(np.int32)


def _year_period(year, month):
    return make_period(f"year:{year}-{month:02d}")


@settings(max_examples=300, deadline=None)
@given(year=YEARS, month=MONTHS, days=DAYS)
def test_start_dates_stay_in_period_and_follow_the_day(year, month, days):
    period = _year_period(year, month)
    dates = benefit_year_start_dates(np.array(days, dtype=np.int32), period)
    first = period.start.date
    last = period.stop.date
    length = (last - first).days + 1
    for day, date in zip(days, dates.tolist()):
        expected = first + datetime.timedelta(days=min(max(day, 1), length) - 1)
        assert date == expected
        assert first <= date <= last
    order = np.argsort(days, kind="stable")
    assert np.all(np.diff(dates[order].astype(int)) >= 0)


def test_blank_day_is_the_period_start():
    period = make_period(2026)
    dates = benefit_year_start_dates(np.array([0, 1, -5]), period)
    assert [str(date) for date in dates] == ["2026-01-01"] * 3
    assert str(dates[0]) == str(period.start)


def test_int32_extremes_stay_in_the_period():
    days = np.array([INT32.min, INT32.min + 1, 0, INT32.max], dtype=np.int32)
    for period, first, last in (
        (make_period(2026), "2026-01-01", "2026-12-31"),
        (make_period("year:2026-02"), "2026-02-01", "2027-01-31"),
    ):
        dates = benefit_year_start_dates(days, period)
        assert [str(date) for date in dates] == [first, first, first, last]


class _Parameters:
    """Stand-in for a formula's parameters(): records each lookup."""

    def __init__(self):
        self.calls = []

    def __call__(self, instant):
        self.calls.append(instant)
        return datetime.date.fromisoformat(instant)


@settings(max_examples=300, deadline=None)
@given(
    year=YEARS,
    days=DAYS,
    kind=st.sampled_from(["scalar", "per_person", "bool"]),
)
def test_lookup_matches_a_per_person_loop(year, days, kind):
    period = make_period(year)
    dates = benefit_year_start_dates(np.array(days), period)
    parameters = _Parameters()
    weights = np.arange(1, len(days) + 1)

    def expected_for(tree, index=None):
        value = tree.toordinal()
        if kind == "scalar":
            return value
        if kind == "per_person":
            return value * (weights if index is None else weights[index])
        return (
            (value + weights) % 2 == 0
            if index is None
            else ((value + weights[index]) % 2 == 0)
        )

    values = read_at_dates(dates, parameters, expected_for)
    broadcast = np.broadcast_to(values, dates.shape)
    for index, date in enumerate(dates.tolist()):
        assert broadcast[index] == expected_for(date, index)
    if kind == "bool":
        assert np.asarray(values).dtype == bool
    assert sorted(parameters.calls) == sorted({str(date) for date in dates})


@settings(max_examples=100, deadline=None)
@given(
    year=YEARS, day=st.integers(min_value=-5, max_value=400), size=st.integers(1, 30)
)
def test_one_date_returns_the_read_itself(year, day, size):
    period = make_period(year)
    dates = benefit_year_start_dates(np.full(size, day), period)
    sentinel = object()
    assert read_at_dates(dates, _Parameters(), lambda tree: sentinel) is sentinel


# Thresholds in cents that float32 cannot hold exactly, by date.
_THRESHOLDS = {
    "first": 4_900.01,
    "second": 5_050.07,
}


@settings(max_examples=300, deadline=None)
@given(
    year=YEARS,
    days=st.lists(st.sampled_from([0, 186]), min_size=1, max_size=20),
    cents=st.lists(st.integers(-3, 3), min_size=20, max_size=20),
)
def test_comparison_inside_read_matches_each_persons_own_date(year, days, cents):
    period = make_period(year)
    dates = benefit_year_start_dates(np.array(days), period)
    first = str(period.start)

    def threshold(tree):
        return _THRESHOLDS["first" if str(tree) == first else "second"]

    # float32 wages within a few cents of each person's own threshold, as
    # Core stores float inputs.
    wages = np.array(
        [threshold(date) + cent / 100 for date, cent in zip(dates.tolist(), cents)],
        dtype=np.float32,
    )
    result = read_at_dates(dates, _Parameters(), lambda tree: wages >= threshold(tree))
    for index, date in enumerate(dates.tolist()):
        own = wages[index : index + 1] >= threshold(date)
        assert result[index] == own[0]
