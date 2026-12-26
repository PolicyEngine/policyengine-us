"""Montana reads the claim's start day as plain numbers, whatever the array's type.

Core keeps an ndarray subclass that is given as input, and YAML cases can't enter one.
"""

import numpy as np
import pytest
from policyengine_core.periods import period as make_period

from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance import (
    _benefit_year_start,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    continues_last_years_claim,
    read_at_claim_start,
)


@pytest.fixture(autouse=True)
def years_with_weeks(monkeypatch):
    """The years with weeks_unemployed entered, for the stand-ins for a person below."""
    years = {2014, 2026}

    def has_input(simulation, name, period):
        return name == "weeks_unemployed" and period.start.year in years

    monkeypatch.setattr(_benefit_year_start, "has_input_for_period", has_input)
    return years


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
        if variable == "unemployment_insurance_benefit_year_start_day":
            return np.array([days[period.start.year]], dtype=np.int32)
        if variable == "weeks_unemployed":
            return np.array([1])
        # The claim history and the wages are the same in both years.
        return np.array([False])

    person.simulation = None
    assert continues_last_years_claim(person, make_period(year)).tolist() == [
        same_claim
    ]


@pytest.mark.parametrize(
    ("last_years_input", "fits_one_claim"),
    [
        ({}, True),
        # An earlier paid benefit year can't be new within one claim.
        ({"unemployment_insurance_received_in_prior_benefit_year": False}, False),
        # Different wages rule out the same base period.
        ({"mt_ui_high_quarter_wages": 13_999}, False),
        ({"mt_ui_second_high_quarter_wages": 12_999}, False),
        ({"mt_ui_base_period_wages": 39_999}, False),
        # Pay since the earlier paid year can't be lower this year within one claim.
        (
            {"unemployment_insurance_insured_wages_since_prior_benefit_year": 30_001},
            False,
        ),
        (
            {"unemployment_insurance_insured_wages_since_prior_benefit_year": 29_999},
            True,
        ),
        # A payment before last January 1 belongs to an older claim.
        ({"mt_ui_benefits_already_paid_reported": 0.01}, False),
        ({"mt_ui_benefits_already_paid_reported": 0}, True),
        # Only eight weeks start from November 8 to December 31.
        ({"weeks_unemployed": 9}, False),
    ],
)
def test_a_blank_day_last_year_needs_inputs_that_fit_one_claim(
    last_years_input, fits_one_claim
):
    # A claim of November 8, 2026, in three copies. Last year's day is blank, or it is
    # that day, or November 9, 2025, which is 52 weeks before.
    start_day = "unemployment_insurance_benefit_year_start_day"
    this_year = {
        "unemployment_insurance_received_in_prior_benefit_year": True,
        "unemployment_insurance_insured_wages_since_prior_benefit_year": 30_000,
        "mt_ui_high_quarter_wages": 14_000,
        "mt_ui_second_high_quarter_wages": 13_000,
        "mt_ui_base_period_wages": 40_000,
        "mt_ui_benefits_already_paid_reported": -1,
        "weeks_unemployed": 8,
    }
    inputs = {2027: this_year, 2026: {**this_year, **last_years_input}}
    days = {2027: [-54, -54, -54], 2026: [0, 312, -53]}

    def person(variable, period):
        year = period.start.year
        if variable == start_day:
            return np.array(days[year], dtype=np.int32)
        return np.array([inputs[year][variable]] * 3)

    person.simulation = None
    # Only a blank day needs the other inputs.
    assert continues_last_years_claim(person, make_period(2027)).tolist() == [
        fits_one_claim,
        True,
        False,
    ]


@pytest.mark.parametrize("weeks_are_entered", [True, False])
def test_last_year_describes_a_claim_only_if_its_weeks_are_entered(
    years_with_weeks, weeks_are_entered
):
    # Three claims of June 14, 2026, with their day in both years. Zero weeks can be a
    # blank beside the others' weeks. If nobody has weeks entered for 2026, these are
    # from an earlier year.
    if not weeks_are_entered:
        years_with_weeks.clear()
    days = {2027: -201, 2026: 165}

    def person(variable, period):
        if variable == "weeks_unemployed":
            return np.array([0, 1, 13])
        assert variable == "unemployment_insurance_benefit_year_start_day"
        return np.full(3, days[period.start.year], dtype=np.int32)

    person.simulation = None
    assert continues_last_years_claim(person, make_period(2027)).tolist() == [
        False,
        weeks_are_entered,
        weeks_are_entered,
    ]
