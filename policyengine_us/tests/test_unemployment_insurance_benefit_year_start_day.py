"""Property tests for the shared unemployment insurance benefit-year start.

State UI models read the amounts their law fixes for a whole benefit year at
the day unemployment_insurance_benefit_year_start_day gives. YAML tests cover
each state's boundary; these tests cover the date arithmetic and the lookup on
sampled days, years and populations, without building the model.

Invariants:

1. Blank is the period's first day: days 0 and 1 give the period's first
   day, the instant an annual period reads. For a calendar year that is
   January 1. Negative days, down to the smallest int32, also give the first
   day for now; they are reserved for benefit years that began in an earlier
   period, and a later change may give them that meaning. Days given as an
   ndarray subclass, such as an unmasked masked array, read as plain days;
   a masked day, or days in more than one dimension, raise ValueError before
   any lookup.
2. Dates stay in the period: a day after the period's last day, up to the
   largest int32, gives its last day; days 1 to the period's length map one
   to one onto its dates. This holds for rolling years such as year:2026-02.
3. Order: a later day never gives an earlier date.
4. Lookup (differential against a per-person loop): every person gets read()
   of the parameters at their own date, and each distinct date is looked up
   once. Sampled returns: integer, float and Boolean scalars, and int64,
   int32, float32 and Boolean arrays with one value per person; arrays keep
   their dtype.
5. One date, one read: when everyone shares a date, the result is read()'s
   own value, so blank input gives exactly what parameters(period) gives. An
   empty population reads parameters(period); read_at_dates itself needs at
   least one date.
6. A comparison made inside read() gives each person what a comparison of
   their float32 wages with their own date's threshold gives, whatever dates
   the rest of the population has.
7. Only day-precision date arrays: read_at_dates takes a plain
   one-dimensional NumPy array of native-order datetime64[D], as
   benefit_year_start_dates returns. It refuses any other type or dtype
   (lists of dates or ISO strings, day numbers, object arrays, masked arrays,
   every other datetime64 unit, byte-swapped dates) with TypeError, and
   another shape, an empty array or a missing date (NaT) with ValueError,
   before any lookup.
8. Filing days (differential against a loop over every day): where the law
   takes the amounts of the filing day, meets_at_start keeps the period's
   first-day result unless every possible filing day gives the same result. A
   maximum that changes and changes back in between counts.
"""

import datetime
from types import SimpleNamespace

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import ParameterNode
from policyengine_core.periods import period as make_period

from policyengine_us.variables.gov.states._ui_requalifying import meets_at_start
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
    read_at_benefit_year_start,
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
    dates = benefit_year_start_dates(np.array([0, 1]), period)
    assert [str(date) for date in dates] == ["2026-01-01"] * 2
    assert str(dates[0]) == str(period.start)
    assert dates.dtype == np.dtype("datetime64[D]") and dates.ndim == 1


def test_negative_days_read_the_period_start_for_now():
    # Reserved for benefit years that began in an earlier period; until a
    # state models those, a negative day reads the period's first day.
    days = np.array([-1, -5, -187, INT32.min], dtype=np.int32)
    dates = benefit_year_start_dates(days, make_period(2026))
    assert [str(date) for date in dates] == ["2026-01-01"] * 4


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


# What read() returns at one date, by kind. The ordinal (about 740,000) times
# a weight up to 40 fits int32; the float32 kind casts it deliberately, and
# the reference applies the same cast.
_PER_PERSON = {
    "int64": lambda value, weights: value * weights.astype(np.int64),
    "int32": lambda value, weights: (value * weights).astype(np.int32),
    "float32": lambda value, weights: (value * weights).astype(np.float32),
    "bool": lambda value, weights: (value + weights) % 2 == 0,
}
_SCALAR = {
    "int_scalar": lambda value: value,
    "float_scalar": lambda value: value + 0.25,
    "bool_scalar": lambda value: value % 2 == 0,
}


@settings(max_examples=300, deadline=None)
@given(
    year=YEARS,
    days=DAYS,
    kind=st.sampled_from(sorted(_PER_PERSON) + sorted(_SCALAR)),
)
def test_lookup_matches_a_per_person_loop(year, days, kind):
    period = make_period(year)
    dates = benefit_year_start_dates(np.array(days), period)
    parameters = _Parameters()
    weights = np.arange(1, len(days) + 1)

    def read(tree):
        if kind in _SCALAR:
            return _SCALAR[kind](tree.toordinal())
        return _PER_PERSON[kind](tree.toordinal(), weights)

    values = read_at_dates(dates, parameters, read)
    broadcast = np.broadcast_to(values, dates.shape)
    for index, date in enumerate(dates.tolist()):
        assert broadcast[index] == np.broadcast_to(read(date), dates.shape)[index]
    if kind in _PER_PERSON:
        assert np.asarray(values).dtype == read(dates.tolist()[0]).dtype
    if kind == "bool_scalar":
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


_LITTLE = np.little_endian

_NOT_DATE_ARRAYS = st.one_of(
    st.lists(st.dates(), min_size=1, max_size=5),
    st.lists(st.dates().map(str), min_size=1, max_size=5),
    st.lists(st.integers(-1_000, 1_000), min_size=1, max_size=5),
    st.lists(st.dates(), min_size=1, max_size=5).map(
        lambda dates: np.array(dates, dtype=object)
    ),
    st.lists(st.dates().map(str), min_size=1, max_size=5).map(np.array),
    st.lists(st.integers(-1_000, 1_000), min_size=1, max_size=5).map(np.array),
    st.lists(st.floats(allow_nan=False), min_size=1, max_size=5).map(np.array),
    st.lists(st.booleans(), min_size=1, max_size=5).map(np.array),
    st.lists(st.integers(-1_000, 1_000), min_size=1, max_size=5).map(
        lambda days: np.array(days, dtype="timedelta64[D]")
    ),
    st.tuples(
        st.lists(st.integers(-1_000, 1_000), min_size=1, max_size=5),
        st.sampled_from(
            ["Y", "M", "W", "h", "m", "s", "ms", "us", "ns", "ps", "fs", "as"]
        ),
    ).map(lambda pair: np.array(pair[0], dtype=f"datetime64[{pair[1]}]")),
    st.lists(st.dates(), min_size=1, max_size=5).map(
        lambda dates: np.array(dates, dtype=">M8[D]" if _LITTLE else "<M8[D]")
    ),
    st.tuples(
        st.lists(st.dates(), min_size=1, max_size=5),
        st.lists(st.booleans(), min_size=5, max_size=5),
    ).map(
        lambda pair: np.ma.masked_array(
            np.array(pair[0], dtype="datetime64[D]"), mask=pair[1][: len(pair[0])]
        )
    ),
    st.dates(),
    st.dates().map(lambda date: np.datetime64(date, "D")),
    st.integers(),
    st.text(max_size=12),
)


@settings(max_examples=300, deadline=None)
@given(dates=_NOT_DATE_ARRAYS)
def test_anything_but_a_date_array_is_refused(dates):
    parameters = _Parameters()
    with pytest.raises(TypeError):
        read_at_dates(dates, parameters, str)
    assert parameters.calls == []


@pytest.mark.parametrize(
    "dates",
    [
        np.array("2026-07-05", dtype="datetime64[D]"),
        np.array([["2026-01-01"], ["2026-07-05"]], dtype="datetime64[D]"),
        np.array([], dtype="datetime64[D]"),
    ],
)
def test_other_shapes_are_refused(dates):
    parameters = _Parameters()
    with pytest.raises(ValueError):
        read_at_dates(dates, parameters, str)
    assert parameters.calls == []


def test_two_dates_get_their_own_values():
    values = {"2026-01-01": 4_900, "2026-07-05": 5_050}
    dates = np.array(["2026-01-01", "2026-07-05"], dtype="datetime64[D]")
    result = read_at_dates(dates, values.__getitem__, lambda tree: tree)
    assert np.broadcast_to(result, (2,)).tolist() == [4_900, 5_050]


def test_a_missing_date_is_refused():
    dates = np.array(["2026-01-01", "NaT"], dtype="datetime64[D]")
    parameters = _Parameters()
    with pytest.raises(ValueError):
        read_at_dates(dates, parameters, str)
    assert parameters.calls == []


def test_a_masked_date_is_refused():
    # A mask would hide the NaT from the missing-date check.
    dates = np.ma.masked_array(
        np.array(["2026-01-01", "NaT"], dtype="datetime64[D]"), mask=[False, True]
    )
    parameters = _Parameters()
    with pytest.raises(TypeError):
        read_at_dates(dates, parameters, str)
    assert parameters.calls == []


def test_empty_population_reads_the_period():
    period = make_period(2026)

    def person(variable, at):
        assert (variable, at) == (
            "unemployment_insurance_benefit_year_start_day",
            period,
        )
        return np.array([], dtype=np.int32)

    def parameters(instant):
        return ("tree", instant)

    def read(tree):
        return ("read", tree)

    assert read_at_benefit_year_start(person, period, parameters, read) == (
        "read",
        ("tree", period),
    )


class _Days(np.ndarray):
    """An ndarray subclass, which Core keeps when it is given as input."""


@pytest.mark.parametrize(
    "days",
    [
        np.array([0, 186], dtype=np.int32).view(_Days),
        np.ma.masked_array(np.array([0, 186], dtype=np.int32), mask=False),
    ],
)
def test_day_subclasses_read_as_plain_days(days):
    period = make_period(2026)
    dates = benefit_year_start_dates(days, period)
    assert type(dates) is np.ndarray
    assert [str(date) for date in dates] == ["2026-01-01", "2026-07-05"]

    def person(variable, at):
        return days

    def parameters(instant):
        return instant

    result = read_at_benefit_year_start(person, period, parameters, str)
    assert np.broadcast_to(result, (2,)).tolist() == ["2026-01-01", "2026-07-05"]


def test_a_masked_day_is_refused():
    days = np.ma.masked_array(np.array([0, 186], dtype=np.int32), mask=[False, True])
    with pytest.raises(ValueError):
        benefit_year_start_dates(days, make_period(2026))


def test_a_single_day_gives_one_date():
    dates = benefit_year_start_dates(np.int32(186), make_period(2026))
    assert [str(date) for date in dates] == ["2026-07-05"]


_NOT_ONE_DAY_PER_PERSON = [
    np.array([[179, 186]], dtype=np.int32),
    np.array([[179, 186], [179, 186]], dtype=np.int32),
    np.zeros((2, 0), dtype=np.int32),
    np.zeros((2, 1), dtype=np.int32),
]


@pytest.mark.parametrize("days", _NOT_ONE_DAY_PER_PERSON)
def test_days_in_other_shapes_are_refused(days):
    # Core checks only an input's length, so these reach a formula.
    with pytest.raises(ValueError):
        benefit_year_start_dates(days, make_period(2026))
    parameters = _Parameters()
    with pytest.raises(ValueError):
        read_at_benefit_year_start(
            lambda variable, at: days, make_period(2026), parameters, str
        )
    assert parameters.calls == []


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


class _Claimants:
    """Stand-in for a formula's person: start days and the parameter tree."""

    def __init__(self, days, tree):
        self.days = np.array(days, dtype=np.int32)
        self.simulation = SimpleNamespace(
            tax_benefit_system=SimpleNamespace(parameters=tree)
        )

    def __call__(self, variable, at):
        assert variable == "unemployment_insurance_benefit_year_start_day"
        return self.days


_WINTER = st.dates(datetime.date(2025, 11, 2), datetime.date(2026, 3, 31))


@settings(max_examples=300, deadline=None)
@given(
    days=st.lists(st.integers(-60, 60), min_size=1, max_size=20),
    values=st.dictionaries(_WINTER, st.sampled_from([275, 282]), max_size=4),
    last_filing_day=st.sampled_from([0, 6, 13, 20]),
)
@example(  # The maximum falls for three days inside the span of the second claim.
    days=[-60, -20, 0],
    values={
        datetime.date(2025, 11, 2): 282,
        datetime.date(2025, 12, 20): 275,
        datetime.date(2025, 12, 23): 282,
        datetime.date(2026, 1, 1): 275,
    },
    last_filing_day=13,
)
@example(  # The maximum rises for one day inside that span.
    days=[-60, -20, 0],
    values={
        datetime.date(2025, 12, 20): 282,
        datetime.date(2025, 12, 21): 275,
        datetime.date(2026, 1, 1): 282,
    },
    last_filing_day=11,
)
def test_filing_days_match_a_loop_over_every_day(days, values, last_filing_day):
    dated = {"2025-11-01": 275} | {str(date): value for date, value in values.items()}
    tree = ParameterNode("", data={"state": {"maximum": {"values": dated}}})
    # Enough pay at 275 a week, too little at 282.
    pay = 6 * 278

    def test(at, undated):
        return np.full(len(days), pay >= 6 * at.state.maximum)

    result = meets_at_start(
        _Claimants(days, tree),
        make_period(2026),
        tree,
        "2025-11-01",
        test,
        last_filing_day,
        "state.maximum",
    )
    first = datetime.date(2026, 1, 1)

    def meets_on(date):
        return pay >= 6 * tree(str(max(date, datetime.date(2025, 11, 1)))).state.maximum

    for index, day in enumerate(days):
        start = first + datetime.timedelta(days=day if day < 0 else max(day, 1) - 1)
        results = {
            meets_on(start + datetime.timedelta(days=late))
            for late in range(last_filing_day + 1)
        }
        same = day != 0 and len(results) == 1
        assert result[index] == (results.pop() if same else meets_on(first))
