"""Data-year projection of reported retirement benefits: what YAML cannot test.

The YAML cases in tests/policy/baseline/gov/ssa/ss check projected amounts
against an independent calculation, and
tests/microsimulation/test_ss_data_year_projection_datasets.py checks the
dataset routes. These household-situation tests check what neither can:

- Under current law, the forward claiming factor built from the full
  retirement age and delayed-credit parameters equals the statutory factor
  that converts the data-year amount. That equality makes the projection
  return the reported amount in its data year for every cohort and claim age,
  not just those the YAML cases cover. It reads two parameter files, not the
  model.
- The switch is off at every date, so no year projects by default, and a
  model without data-year inputs reads none of them.
- A record with inconsistent or incomplete data-year inputs, or one the
  projection must pay and cannot, fails rather than paying zero or one of two
  amounts, as does a fractional or negative data year or data-year age as
  core stores it (a 32-bit float, so one within float rounding of a whole
  number is that number), whether a situation or set_input stores it, and a
  negative public amount on a record with a data year. So does a record from an
  earlier data year whose cohort moves and that carries any calendar-year
  input the Social Security levers read, each checked on its own. YAML cases
  cannot expect an error.
- No run projects into a period that core does not store as a calendar
  year, a household situation included, and a survivor base stored for such
  a period mixes the record there.
- A record's result does not depend on another person's inputs. A branch
  that stores, after calculating, a data-year input or an input the checks
  skipped checks it; a root keeps results already calculated, as core does
  for every input, so these tests store on a branch. The checks count only
  calendar years as years that hold an input, and each data-year input
  refuses another period as it is stored, since core carries an input for
  twelve months from another month, or for several years, into later
  calendar years. The load check predicts the keys core stores an input
  under. A masked entry counts as missing, for the reweighting marker and
  for the data-year inputs, which raise as it is stored.
- A multi-year retirement total, which Core pays without the retirement base
  formula, is refused in any year it touches with the switch on, and beside
  data-year inputs.
"""

from datetime import date
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from policyengine_core.parameters import load_parameter_file

from policyengine_us.tools.social_security.data_year_projection import (
    PROJECTION_OUTPUTS,
    check_reweighting_marker_input,
    data_year_claiming_factor,
    parameter_claiming_factor,
)

PARAMETERS = Path(__file__).resolve().parents[2] / "parameters"
SOCIAL_SECURITY = PARAMETERS / "gov" / "ssa" / "social_security"


def test_parameter_claiming_factor_matches_the_statutory_factor():
    fra = load_parameter_file(
        str(SOCIAL_SECURITY / "full_retirement_age_by_birth_year.yaml"),
        "full_retirement_age_by_birth_year",
    )("2029-01-01")
    credits = load_parameter_file(
        str(
            SOCIAL_SECURITY
            / "retirement_age_adjustment"
            / "delayed_retirement"
            / "credit_rates.yaml"
        ),
        "credit_rates",
    )("2029-01-01")
    checked = 0
    for cohort in range(1921, 1981):
        for claim_months in range(744, 841):
            expected = data_year_claiming_factor(cohort + 62, claim_months)
            actual = parameter_claiming_factor(
                fra.calc(cohort), credits.calc(cohort), claim_months
            )
            assert isinstance(actual, Fraction)
            assert actual == expected, (cohort, claim_months)
            checked += 1
    assert checked == 60 * 97


SWITCH_FILE = (
    PARAMETERS
    / "gov"
    / "simulation"
    / ("project_reported_social_security_retirement.yaml")
)


def test_the_projection_switch_is_off_at_every_date():
    switch = load_parameter_file(str(SWITCH_FILE), "switch")
    assert switch.values_list
    assert not any(entry.value for entry in switch.values_list)


def switch_on():
    from policyengine_core.reforms import Reform

    return Reform.from_dict(
        {
            "gov.simulation.project_reported_social_security_retirement": {
                "2024-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )


@pytest.fixture(scope="module")
def switched_system():
    """One system with the switch on, shared by this file's household
    situations and released after them. It is derived from the shared
    default system when that gives the same result, as simulations do."""
    from policyengine_us.system import CountryTaxBenefitSystem, system

    if system.can_derive_reform_systems():
        return system.derive_reform_system(switch_on())
    return CountryTaxBenefitSystem(reform=switch_on())


DATA_YEAR_ONLY = {
    "social_security_retirement_data_year": {2029: 2024},
    "social_security_retirement_data_year_reported": {2029: 20_000},
}
DIFFERENT_PUBLIC_AMOUNT = "and a different public amount for 2029"
WHOLE_NUMBERS = "data-year ages must be nonnegative whole numbers"
NEGATIVE_PUBLIC_AMOUNT = "negative or non-finite social_security_retirement_reported"


@pytest.mark.parametrize(
    "people, switch, message",
    [
        (
            # A year file holds no input for the data year, so a public
            # amount beside the data-year amount cannot be checked against it.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2029: 26_000},
                }
            },
            True,
            DIFFERENT_PUBLIC_AMOUNT,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2029: 26_000},
                }
            },
            False,
            DIFFERENT_PUBLIC_AMOUNT,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2024: 21_000},
                }
            },
            False,
            DIFFERENT_PUBLIC_AMOUNT,
        ),
        (
            # One record's consistent forms do not clear its neighbour's.
            {
                "same": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2024: 20_000},
                },
                "different": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2024: 21_000},
                },
            },
            True,
            "^1 records hold .*" + DIFFERENT_PUBLIC_AMOUNT,
        ),
        (
            {"p": {"social_security_retirement_data_year_reported": {2029: 20_000}}},
            False,
            "amount or age without social_security_retirement_data_year",
        ),
        (
            # The amount reported in 2024 is one number in every year.
            {
                "p": {
                    "age": {2029: 70},
                    "social_security_retirement_data_year": {2024: 2024, 2029: 2024},
                    "social_security_retirement_data_year_reported": {
                        2024: 20_000,
                        2029: 21_000,
                    },
                }
            },
            False,
            "data-year amount in 2029 that differs",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_reported": {2029: -1},
                }
            },
            False,
            "data-year amounts must be finite",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_reported": {
                        2029: float("inf")
                    },
                }
            },
            False,
            "data-year amounts must be finite",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year": {2029: -1},
                }
            },
            False,
            WHOLE_NUMBERS,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: -1},
                }
            },
            False,
            WHOLE_NUMBERS,
        ),
        ({"p": DATA_YEAR_ONLY}, False, "must be true to pay"),
        (
            {"p": {**DATA_YEAR_ONLY, "age": {2029: 61}}},
            True,
            "the data-year projection does not cover them",
        ),
        (
            # A mixed record stays on the reported route, which has no public
            # amount to pay.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_survivors_reported": {2029: 5_000},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year": {2029: 2030},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            # Paid at 66 in 2024, it cannot have claimed at 70.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "age": {2029: 66},
                    "social_security_retirement_claim_age_months": {2029: 840},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            {"p": {"social_security_retirement_reported": {2024: 20_000}}},
            True,
            "covers but no social_security_retirement_data_year",
        ),
        (
            # Age 70 in 2029 is the 1959 cohort; 1954 is the 2024 record's.
            {"p": {**DATA_YEAR_ONLY, "birth_year": {2029: 1954}}},
            False,
            "calendar-year input in 2029",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_entitlement_year": {2029: 2016},
                }
            },
            True,
            "calendar-year input in 2029",
        ),
        (
            # Dropping the amount to zero in a later year is a change too.
            {
                "p": {
                    "social_security_retirement_data_year": {2024: 2024, 2029: 2024},
                    "social_security_retirement_data_year_reported": {
                        2024: 20_000,
                        2029: 0,
                    },
                }
            },
            False,
            "data-year amount in 2029 that differs",
        ),
        (
            # Another person's input for 2024 fills a default zero for this
            # record there, which is no public amount equal to one cent.
            {
                "p": {
                    "social_security_retirement_data_year": {2029: 2024},
                    "social_security_retirement_data_year_reported": {2029: 0.01},
                    "social_security_retirement_reported": {2029: 26_000},
                },
                "q": {"social_security_retirement_reported": {2024: 20_000}},
            },
            False,
            "^1 records hold .*" + DIFFERENT_PUBLIC_AMOUNT,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: 71},
                }
            },
            False,
            "data-year age above their age in 2029",
        ),
        (
            # Age 70 in 2029 with a 2024 data year allows ages 64 to 70 in d.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: 63},
                }
            },
            False,
            "below it by more than one year plus the years since their data year",
        ),
        (
            # In the data year itself there is no birthday to allow for.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year": {2029: 2029},
                    "social_security_retirement_data_year_age": {2029: 69},
                }
            },
            False,
            "for a data year of 2029, other than their age in 2029",
        ),
        (
            {"p": {"social_security_retirement_data_year_age": {2029: 65}}},
            False,
            "amount or age without social_security_retirement_data_year",
        ),
        (
            # 62 in 2024 and 63 in 2029: the cohort moves from 2024 to 2028,
            # so a first COLA year from 2024's cohort belongs to d.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "age": {2029: 63},
                    "social_security_retirement_data_year_age": {2029: 62},
                    "social_security_retirement_first_cola_year": {2029: 2025},
                }
            },
            True,
            "calendar-year input in 2029",
        ),
        (
            # A final survivor override, with its reported twin at zero.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_survivors": {2029: 5_000},
                    "social_security_survivors_reported": {2029: 0},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_survivors_source": {2029: "history"},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            # A stored sibling base pays with no reported amount: mixed.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_survivors_base": {2029: 5_000},
                }
            },
            True,
            "the data-year projection does not cover them",
        ),
        (
            # Zero is the routing sentinel: no tolerance crosses it, either way.
            {
                "cent_dropped_to_zero": {
                    "social_security_retirement_data_year": {2024: 2024, 2029: 2024},
                    "social_security_retirement_data_year_reported": {
                        2024: 0.01,
                        2029: 0,
                    },
                },
                "zero_raised_to_a_cent": {
                    "social_security_retirement_data_year": {2024: 2024, 2029: 2024},
                    "social_security_retirement_data_year_reported": {
                        2024: 0,
                        2029: 0.01,
                    },
                },
            },
            True,
            "^2 records hold a Social Security retirement data-year amount in "
            "2029 that differs",
        ),
        (
            # Stored as an integer, -0.5 would become zero, which means not
            # supplied, and the record would be projected at a fixed age.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: -0.5},
                }
            },
            True,
            WHOLE_NUMBERS,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year": {2029: 2024.5},
                }
            },
            True,
            WHOLE_NUMBERS,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: 69.5},
                }
            },
            True,
            WHOLE_NUMBERS,
        ),
        (
            # A cast to int would saturate, or wrap to a negative number read
            # as not supplied, depending on the platform.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_data_year_age": {2029: 1e19},
                }
            },
            True,
            WHOLE_NUMBERS,
        ),
        (
            # A negative public amount compares as none in the both-forms
            # check, which would leave the record in data-year form only and
            # project it; a stored factor skips the factor formula's own sign
            # check.
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2029: -100},
                    "social_security_retirement_pia_ratio_factor": {2029: 1},
                }
            },
            True,
            NEGATIVE_PUBLIC_AMOUNT,
        ),
        (
            {
                "p": {
                    **DATA_YEAR_ONLY,
                    "social_security_retirement_reported": {2029: float("-inf")},
                    "social_security_retirement_pia_ratio_factor": {2029: 1},
                }
            },
            True,
            NEGATIVE_PUBLIC_AMOUNT,
        ),
    ],
    ids=[
        "both_forms_in_a_year_file",
        "both_forms_in_a_year_file_switch_off",
        "different_amount_in_the_data_year",
        "neighbour_does_not_clear",
        "amount_without_year",
        "data_year_amount_changed",
        "negative_amount",
        "infinite_amount",
        "negative_year",
        "negative_data_year_age",
        "switch_off",
        "not_projected",
        "mixed_in_data_year_form",
        "data_year_after_scoring_year",
        "claim_age_after_data_year_age",
        "covered_without_data_year",
        "birth_year_in_a_projected_year",
        "entitlement_year_in_a_projected_year",
        "data_year_amount_dropped_to_zero",
        "default_zero_in_the_data_year",
        "data_year_age_above_age",
        "data_year_age_far_below_age",
        "data_year_age_in_the_scoring_year",
        "data_year_age_without_year",
        "partially_aged_record_with_first_cola_year",
        "final_survivor_override",
        "calculated_survivor_source",
        "stored_survivor_base",
        "data_year_amount_zero_status_changed",
        "fractional_negative_data_year_age",
        "fractional_data_year",
        "fractional_data_year_age",
        "too_large_data_year_age",
        "negative_public_amount_with_a_stored_factor",
        "negative_infinite_public_amount_with_a_stored_factor",
    ],
)
def test_inconsistent_or_unpayable_data_year_inputs_fail(
    people, switch, message, switched_system
):
    from policyengine_us import Simulation

    situation = {
        "people": {
            name: {"age": {2029: 70}, **inputs} for name, inputs in people.items()
        },
        "households": {"h": {"members": list(people)}},
    }
    if switch:
        simulation = Simulation(situation=situation, tax_benefit_system=switched_system)
    else:
        simulation = Simulation(situation=situation)
    with pytest.raises(ValueError, match=message):
        simulation.calculate("social_security_retirement", 2029)


DATE_INPUTS = (
    "ss_calculator_birth_date",
    "ss_calculator_worker_birth_date",
    "ss_calculator_entitlement_month",
    "ss_calculator_death_date",
)
GUARDED_CALENDAR_INPUTS = (
    *(
        f"social_security_{component}_{field}"
        for component in ("retirement", "survivors", "dependents", "disability")
        for field in ("worker_eligibility_year", "entitlement_year", "first_cola_year")
    ),
    "social_security_worker_computation_year",
    "ss_calculator_eligibility_year",
    "ss_calculator_worker_birth_year",
    "ss_calculator_death_year",
    *DATE_INPUTS,
)


@pytest.mark.parametrize("name", GUARDED_CALENDAR_INPUTS)
def test_every_calendar_year_input_is_guarded(name, switched_system):
    """A fixed-age record from an earlier data year stands in for a later
    cohort, so each calendar-year input the Social Security levers read
    raises on its own. The household calculator's inputs are fixed for all
    years."""
    from policyengine_us import Simulation

    value = "2016-01-02" if name in DATE_INPUTS else 2016
    supplied = (
        {"eternity": value} if name.startswith("ss_calculator_") else {2029: value}
    )
    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2029: 70}, **DATA_YEAR_ONLY, name: supplied}},
            "households": {"h": {"members": ["p"]}},
        },
        tax_benefit_system=switched_system,
    )
    with pytest.raises(ValueError, match="calendar-year input in 2029"):
        simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        )


def test_missing_dates_do_not_count_as_supplied():
    from policyengine_us.tools.social_security.data_year_projection import (
        _supplied_dates,
    )

    import pandas as pd
    from datetime import datetime

    values = np.array(
        [
            "1954-03-01",
            "",
            "  ",
            None,
            float("nan"),
            b"",
            b"1960-01-02",
            date(1954, 3, 1),
            datetime(1960, 1, 2),
            np.datetime64("1954-03-01"),
            np.datetime64("NaT"),
            pd.NaT,
            pd.NA,
            pd.Timestamp("1954-03-01"),
            # What numpy makes of a nanosecond date cast to an object.
            -499_824_000_000_000_000,
        ],
        dtype=object,
    )
    assert list(_supplied_dates(values)) == [
        True,
        False,
        False,
        False,
        False,
        False,
        True,
        True,
        True,
        True,
        False,
        False,
        False,
        True,
        True,
    ]
    # Core casts a date column to an object array for these holders: numpy
    # gives an integer for a date at nanosecond precision and None for NaT.
    nanoseconds = np.array(["1954-03-01", "NaT"], dtype="datetime64[ns]")
    assert list(_supplied_dates(nanoseconds.astype(object))) == [True, False]


@pytest.mark.parametrize(
    "birth_date",
    [
        np.array([date(1954, 3, 1)], dtype=object),
        np.array(["1954-03-01"], dtype="datetime64[D]"),
        # Core casts this to an object array, in which numpy makes the date
        # an integer.
        np.array(["1954-03-01"], dtype="datetime64[ns]"),
    ],
    ids=["date_object", "datetime64_day", "datetime64_nanosecond"],
)
def test_a_date_object_counts_as_a_supplied_date(switched_system, birth_date):
    """Core keeps a date set for the household calculator's birth date as an
    object: a date object, or an integer for a date at nanosecond
    precision. Either guards a fixed-age record from an earlier data year as
    a date string does."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2029: 70}, **DATA_YEAR_ONLY}},
            "households": {"h": {"members": ["p"]}},
        },
        tax_benefit_system=switched_system,
    )
    simulation.set_input("ss_calculator_birth_date", "eternity", birth_date)
    with pytest.raises(ValueError, match="calendar-year input in 2029"):
        simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        )


def test_a_missing_nanosecond_date_does_not_guard_a_record(switched_system):
    """NaT at nanosecond precision becomes None as core stores it, so it
    holds no date and the same record is projected."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2029: 70}, **DATA_YEAR_ONLY}},
            "households": {"h": {"members": ["p"]}},
        },
        tax_benefit_system=switched_system,
    )
    simulation.set_input(
        "ss_calculator_birth_date",
        "eternity",
        np.array(["NaT"], dtype="datetime64[ns]"),
    )
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [True]


def test_only_calendar_year_inputs_count_as_years_held():
    """The checks' lookups of the years that hold an input count calendar
    years only, not an input for a twelve-month period that starts in
    another month or spans several years. Core carries such an input into
    later calendar years, so the data-year inputs refuse one as it is stored
    (next test), and for them these lookups count every input. A small Core
    model is enough: the lookup reads only which periods the holder stores."""
    from policyengine_core.country_template import CountryTaxBenefitSystem
    from policyengine_core.simulations import SimulationBuilder

    from policyengine_us.tools.social_security.data_year_projection import (
        _input_years,
    )

    simulation = SimulationBuilder().build_from_entities(
        CountryTaxBenefitSystem(),
        {"persons": {"a": {}}, "households": {"h": {"parents": ["a"]}}},
    )
    for period in ("2025", "year:2026-07", "year:2027:2"):
        simulation.set_input("household_weight", period, np.array([1.0]))
    assert _input_years(simulation, "household_weight") == {2025}


DATA_YEAR_VALUES = (
    ("social_security_retirement_data_year", 2024),
    ("social_security_retirement_data_year_reported", 20_000.0),
    ("social_security_retirement_data_year_age", 65),
)


def test_data_year_inputs_are_stored_for_calendar_years_only():
    """Core carries an input for twelve months from July, or for two years,
    into later calendar years, where the history checks count calendar years
    only, so each data-year input refuses such a period as it is stored,
    whatever the switch. Core stores an input for twelve months from January
    as the calendar year's, which passes."""
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation({"p": {}}))
    for name, value in DATA_YEAR_VALUES:
        for period in ("year:2025-07", "month:2025-07:12", "year:2025:2"):
            with pytest.raises(ValueError, match="which is not a calendar year"):
                simulation.set_input(name, period, np.array([value]))
        simulation.set_input(name, "month:2025-01:12", np.array([value]))


@pytest.mark.parametrize("period", ("2025", "2025-01"))
def test_a_masked_data_year_input_entry_raises_as_it_is_stored(period):
    """Core stores a masked array as it is, and every read drops the mask
    and returns the value under it, so a masked data year, amount or age
    would project from a hidden value. Each raises as it is stored, whatever
    the switch: for the year directly, and for its January through core's
    set_input helper, which keeps the mask and stores the calendar year. A
    masked array with no masked entry stores."""
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation({"p": {}}))
    for name, value in DATA_YEAR_VALUES:
        with pytest.raises(ValueError, match="a masked entry is missing"):
            simulation.set_input(name, period, np.ma.masked_array([value], mask=[True]))
        simulation.set_input(name, period, np.ma.masked_array([value]))


def test_a_situation_cannot_hide_a_changed_amount_in_rolling_years(
    switched_system,
):
    """Two reports tagged 2024, for the twelve months from July 2024 and from
    July 2025, differ. Stored, 2029 would read the later one, 30,000, carried
    forward, while the amount-history check, which counts calendar years,
    compared neither; each raises as the situation is built instead."""
    from policyengine_us import Simulation

    rolling = {"year:2024-07": 20_000, "year:2025-07": 30_000}
    with pytest.raises(ValueError, match="which is not a calendar year"):
        Simulation(
            situation=situation(
                {
                    "p": {
                        "social_security_retirement_data_year": {
                            period: 2024 for period in rolling
                        },
                        "social_security_retirement_data_year_reported": rolling,
                    }
                }
            ),
            tax_benefit_system=switched_system,
        )


@pytest.mark.parametrize("period", ("2029", "2029-01"))
def test_a_fractional_data_year_age_stored_by_set_input_raises(period, switched_system):
    """A dataset loader stores each column with set_input, for its year or,
    through core's set_input helper, for its January. A data-year age of
    -0.5 reaches the check as it is, rather than truncated to zero, which
    means not supplied and would project the record at a fixed age."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation({"p": DATA_YEAR_ONLY}), tax_benefit_system=switched_system
    )
    simulation.set_input(
        "social_security_retirement_data_year_age", period, np.array([-0.5])
    )
    with pytest.raises(ValueError, match=WHOLE_NUMBERS):
        simulation.calculate("social_security_retirement", 2029)


def test_stored_keys_are_the_keys_core_stores():
    """The load check judges a pending store under the keys core will store
    it under. Core runs a variable's set_input helper only when it has one
    and the period's unit differs from its own: two years of a yearly
    variable stay under year:2023:2, and six months from March of one
    without a helper under their own key. A small Core model is enough: the
    prediction reads only the holder's variable."""
    from policyengine_core.country_template import CountryTaxBenefitSystem
    from policyengine_core.country_template.entities import Person
    from policyengine_core.periods import MONTH, YEAR
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_core.variables import Variable

    from policyengine_us.tools.social_security.data_year_projection import (
        _stored_keys,
    )

    system = CountryTaxBenefitSystem()
    probes = {
        "yearly_with_helper": (YEAR, True),
        "yearly_without_helper": (YEAR, False),
        "monthly_with_helper": (MONTH, True),
        "monthly_without_helper": (MONTH, False),
    }
    for name, (unit, helper) in probes.items():
        attributes = dict(
            value_type=float, entity=Person, definition_period=unit, label=name
        )
        if not helper:
            attributes["set_input"] = None
        system.add_variable(type(name, (Variable,), attributes))
    for name in probes:
        for period in (
            "2023",
            "year:2023:2",
            "year:2023-07",
            "year:2023-07:2",
            "month:2023-01:12",
            "month:2023-03:6",
            "month:2023-01:24",
            "month:2023-07:12",
            "2023-03",
        ):
            simulation = SimulationBuilder().build_default_simulation(system, 2)
            simulation.set_input(name, period, np.array([10.0, 20.0]))
            holder = simulation.get_holder(name)
            stored = set(holder.get_input_periods(simulation.branch_name))
            assert _stored_keys(holder, period) == stored, (name, period)


ROLLING = "year:2026-07"


def stored_for_2026(**inputs):
    """A record aged 70 whose inputs are stored for 2026 only: core carries
    each into the twelve months from July 2026."""
    return {
        "age": {2026: 70},
        "social_security_retirement_data_year": {2026: 2024},
        "social_security_retirement_data_year_reported": {2026: 20_000},
        **inputs,
    }


@pytest.mark.parametrize(
    "inputs",
    ({}, {"social_security_retirement_reported": {2024: 20_000}}),
    ids=("data_year_form_only", "both_forms"),
)
def test_no_run_projects_into_a_period_that_is_not_a_calendar_year(
    inputs, switched_system
):
    """Core answers a request for the twelve months from July 2026 from the
    2026 inputs it carries into it. The projection is for calendar years and
    its checks compare calendar-year inputs, so a household situation, as a
    dataset does, raises before it projects a record into that period,
    rather than paying the projection for 2026 to a record stored only in
    data-year form or, instead of its reported amount, to one stored in both
    forms."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation({"p": stored_for_2026(**inputs)}),
        tax_benefit_system=switched_system,
    )
    with pytest.raises(ValueError, match="which is not a calendar year"):
        simulation.calculate("social_security_retirement", ROLLING)


def test_a_sibling_base_stored_for_a_rolling_year_mixes_the_record(
    switched_system,
):
    """Core pays a survivor base stored for the twelve months from July 2026
    for that period, so the record is mixed there and stays on the reported
    route, which has no amount to pay for a record stored only in data-year
    form. (The baseline YAML case for this period checks the same record
    stored in both forms, which the reported route pays.)"""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation(
            {"p": stored_for_2026(social_security_survivors_base={ROLLING: 5_000})}
        ),
        tax_benefit_system=switched_system,
    )
    with pytest.raises(
        ValueError, match="the data-year projection does not cover them"
    ):
        simulation.calculate("social_security_retirement", ROLLING)


@pytest.mark.parametrize(
    "value",
    (
        np.ma.masked_array([True, True], mask=[True, False]),
        np.ma.masked_array([1.0, 0.0], mask=[True, False]),
    ),
)
def test_a_masked_reweighting_marker_entry_counts_as_missing(value):
    """np.asarray drops a mask and would read a masked entry as the value
    under it, so the marker check counts a masked entry as missing. An
    unmasked masked array passes."""
    with pytest.raises(ValueError, match="1 households have a missing"):
        check_reweighting_marker_input(value, 2026)
    check_reweighting_marker_input(np.ma.masked_array([True, False]), 2026)


def situation(people):
    return {
        "people": {
            name: {"age": {2029: 70}, **inputs} for name, inputs in people.items()
        },
        "households": {"h": {"members": list(people)}},
    }


def test_another_persons_age_input_does_not_change_a_record(switched_system):
    """Ages in the data year come from the record's own data-year age, never
    from age inputs for d: there, a person without one would read the default
    age (40) that another person's input fills in, and 40 lies between 62 in
    2045 and 21 years earlier."""
    from policyengine_us import Simulation

    record = {
        "age": {2045: 62},
        "social_security_retirement_data_year": {2045: 2024},
        "social_security_retirement_data_year_reported": {2045: 20_000},
    }
    amounts = []
    for people in (
        {"p": record},
        {"p": record, "q": {"age": {2024: 30, 2045: 51}}},
    ):
        simulation = Simulation(
            situation=situation(people), tax_benefit_system=switched_system
        )
        assert simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2045
        )[0]
        amounts.append(simulation.calculate("social_security_retirement", 2045)[0])
    assert amounts[0] > 0
    assert amounts[1] == pytest.approx(amounts[0], abs=0.01)


def test_without_data_year_inputs_the_checks_read_none(monkeypatch):
    """Without any data-year input, the checks look up which inputs are
    stored and return without reading a data-year array. The spy records
    each variable a formula reads; none of the data-year inputs is among
    them."""
    from policyengine_us import Simulation
    from policyengine_us.tools.social_security import data_year_projection

    looked_up = []
    has_inputs = data_year_projection._has_inputs

    def counted(simulation, name):
        looked_up.append(name)
        return has_inputs(simulation, name)

    monkeypatch.setattr(data_year_projection, "_has_inputs", counted)
    simulation = Simulation(
        situation=situation(
            {"p": {"social_security_retirement_reported": {2029: 20_000}}}
        )
    )
    read = []
    calculate = simulation.calculate

    def spy(variable_name, *args, **kwargs):
        read.append(variable_name)
        return calculate(variable_name, *args, **kwargs)

    simulation.calculate = spy
    assert simulation.calculate("social_security_retirement", 2029)[0] > 0
    assert "social_security_retirement_data_year" in looked_up
    assert "social_security_retirement_reported" in read
    assert not set(read) & set(data_year_projection.DATA_YEAR_INPUTS)


def test_a_branch_rechecks_after_storing_data_year_inputs():
    """The checks' early return reads no data-year input, so it records those
    reads as derived. A branch that then stores data-year inputs drops the
    result and checks again, as it would after a read. The checks run with
    the switch off too."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation(
            {"p": {"social_security_retirement_reported": {2029: 26_000}}}
        )
    )
    branch = simulation.get_branch("data_year")
    assert branch.calculate("social_security_retirement", 2029)[0] > 0
    branch.set_input("social_security_retirement_data_year", 2029, np.array([2024]))
    branch.set_input(
        "social_security_retirement_data_year_reported", 2029, np.array([21_000.0])
    )
    with pytest.raises(ValueError, match=DIFFERENT_PUBLIC_AMOUNT):
        branch.calculate("social_security_retirement", 2029)


def test_a_branch_rechecks_inputs_the_checks_skipped(switched_system):
    """The checks look up which years hold an input and skip the reads where
    none does: a birth year in the scoring year, a benefit or the data-year
    amount stored for the data year. Each lookup counts as a read, so a
    branch that stores such an input after the projection was calculated,
    here by the branch's parent, drops it and checks again. The survivor
    amount is stored for 2029, as a dataset stores it every year, so reading
    it there records nothing for 2024."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation(
            {"p": {**DATA_YEAR_ONLY, "social_security_survivors_reported": {2029: 0}}}
        ),
        tax_benefit_system=switched_system,
    )
    projected = "social_security_retirement_projected_from_data_year"
    assert simulation.calculate(projected, 2029)[0]
    # The projection read neither, so only the recorded lookups drop it.
    assert not simulation.get_holder("birth_year").get_known_periods()
    assert not simulation.get_holder("social_security_survivors").get_known_periods()

    # Age 70 in 2029 is the 1959 cohort; 1954 is the 2024 record's.
    birth = simulation.get_branch("birth")
    birth.set_input("birth_year", 2029, np.array([1954]))
    with pytest.raises(ValueError, match="calendar-year input in 2029"):
        birth.calculate(projected, 2029)

    # A final survivor override in the data year mixes the record there.
    survivor = simulation.get_branch("survivor")
    survivor.set_input("social_security_survivors", 2024, np.array([5_000.0]))
    assert not survivor.calculate(projected, 2029)[0]
    with pytest.raises(ValueError, match="the data-year projection does not cover"):
        survivor.calculate("social_security_retirement", 2029)

    # The amount stored for the data year differs from the one for 2029.
    amount = simulation.get_branch("amount")
    amount.set_input("social_security_retirement_data_year", 2024, np.array([2024]))
    amount.set_input(
        "social_security_retirement_data_year_reported", 2024, np.array([25_000.0])
    )
    with pytest.raises(ValueError, match="data-year amount in 2029 that differs"):
        amount.calculate(projected, 2029)


MULTI_YEAR = "year:2029:2"
MULTI_YEAR_MESSAGE = "multi-year social_security_retirement amount"


@pytest.mark.parametrize(
    "inputs, switch, period",
    [
        # Switch on and no data year: each annual read raises for this
        # covered record, so the multi-year read must too.
        ({"social_security_retirement": {MULTI_YEAR: 52_000}}, True, MULTI_YEAR),
        (
            {"social_security_retirement_reported": {MULTI_YEAR: 52_000}},
            True,
            MULTI_YEAR,
        ),
        # Data-year inputs: the checks hold whatever the switch.
        (
            {"social_security_retirement": {MULTI_YEAR: 52_000}, **DATA_YEAR_ONLY},
            False,
            MULTI_YEAR,
        ),
        # A zero total beside a data-year amount: annual reads project it.
        (
            {"social_security_retirement": {MULTI_YEAR: 0}, **DATA_YEAR_ONLY},
            True,
            MULTI_YEAR,
        ),
        # The switch is on from 2024, so a total for 2023 and 2024 reaches it.
        (
            {"social_security_retirement": {"year:2023:2": 52_000}},
            True,
            "year:2023:2",
        ),
        # An exact multi-year benefit base skips the base formula too.
        (
            {"social_security_retirement_base": {MULTI_YEAR: 52_000}},
            True,
            MULTI_YEAR,
        ),
        (
            {
                "social_security_retirement_base": {MULTI_YEAR: 52_000},
                **DATA_YEAR_ONLY,
            },
            False,
            MULTI_YEAR,
        ),
    ],
    ids=[
        "public_total_switch_on",
        "reported_total_switch_on",
        "total_beside_data_year_inputs",
        "zero_total_beside_data_year_inputs",
        "total_reaching_a_switched_year",
        "base_total_switch_on",
        "base_total_beside_data_year_inputs",
    ],
)
def test_a_multi_year_retirement_total_cannot_skip_the_data_year_checks(
    inputs, switch, period, switched_system
):
    """Core answers a multi-year request from an exact multi-year total, or
    an exact multi-year base, times the annual levers, without the retirement
    base formula that projects records and checks their data-year inputs.
    Such a total is refused in any year it touches with the switch on, and
    beside data-year inputs."""
    from policyengine_us import Simulation

    if switch:
        simulation = Simulation(
            situation=situation({"p": inputs}), tax_benefit_system=switched_system
        )
    else:
        simulation = Simulation(situation=situation({"p": inputs}))
    with pytest.raises(ValueError, match=MULTI_YEAR_MESSAGE):
        simulation.calculate("social_security_retirement", period)


def test_a_branch_rechecks_a_multi_year_total_after_storing_data_year_inputs():
    """Switch off, no data-year input: the multi-year total pays as before.
    A branch that then stores a data year drops that result and refuses it."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation({"p": {"social_security_retirement": {MULTI_YEAR: 52_000}}})
    )
    branch = simulation.get_branch("multi_year_data_year")
    assert branch.calculate("social_security_retirement", MULTI_YEAR)[0] == (
        pytest.approx(52_000)
    )
    branch.set_input("social_security_retirement_data_year", 2029, np.array([2024]))
    with pytest.raises(ValueError, match=MULTI_YEAR_MESSAGE):
        branch.calculate("social_security_retirement", MULTI_YEAR)


class _RecordingPerson:
    """Records the variables a formula reads, in order, and answers each with
    an array for two records on the reported route."""

    def __init__(self):
        self.reads = []

    def __call__(self, name, period):
        from policyengine_us.tools.social_security_benefit_levers import (
            SocialSecurityBenefitSource,
        )

        self.reads.append(name)
        if name.endswith("_source"):
            return np.array([SocialSecurityBenefitSource.reported] * 2, dtype=object)
        if name.endswith("_projected_from_data_year"):
            return np.array([True, False])
        return np.full(2, 2.0)


def _switch_parameters(on):
    from types import SimpleNamespace

    def parameters(period):
        return SimpleNamespace(
            gov=SimpleNamespace(
                simulation=SimpleNamespace(
                    project_reported_social_security_retirement=on
                )
            )
        )

    return parameters


def _lever_reads(component, extra=()):
    prefix = f"social_security_{component}"
    return [
        f"{prefix}_base",
        f"{prefix}_source",
        f"{prefix}_joint_cola_factor",
        f"{prefix}_pia_ratio_factor",
        *extra,
        "social_security_across_the_board_factor",
        f"{prefix}_payable_factor",
    ]


@pytest.mark.parametrize("component", ["survivors", "dependents", "disability"])
def test_the_benefit_levers_read_their_inputs_in_one_order(component):
    """Every benefit reads its base, source, joint COLA factor and PIA-ratio
    factor in that order, so a reform's ``requires_computation_after`` on any
    of them holds as it does without the data-year projection."""
    from policyengine_us.tools.social_security_benefit_levers import (
        benefit_with_levers,
    )

    person = _RecordingPerson()
    benefit_with_levers(person, 2026, component)
    assert person.reads == _lever_reads(component)


@pytest.mark.parametrize("switch", [False, True])
def test_the_retirement_benefit_reads_its_inputs_in_the_same_order(switch):
    """With the switch off, the retirement benefit reads what the others
    read, in the same order. With it on, it reads whether each record is
    projected right after the PIA-ratio factor, and applies the factor only
    to records that are not: 2 x 2 x 2 x 2 x 2 for the second record, and one
    factor less for the first."""
    from policyengine_us.variables.gov.ssa.ss.social_security_retirement import (
        social_security_retirement,
    )

    person = _RecordingPerson()
    benefit = social_security_retirement.formula(
        person, 2026, _switch_parameters(switch)
    )
    extra = ("social_security_retirement_projected_from_data_year",) if switch else ()
    assert person.reads == _lever_reads("retirement", extra)
    assert list(benefit) == ([16.0, 32.0] if switch else [32.0, 32.0])


def _household(people, switch, switched_system):
    from policyengine_us import Simulation

    if switch:
        return Simulation(
            situation=situation(people), tax_benefit_system=switched_system
        )
    return Simulation(situation=situation(people))


BESIDE_DATA_YEAR = "beside data-year inputs"
# A stored override for two years, or for twelve months from July, is stored
# under that key and read only by a request for it.
OVERRIDE_KEYS = ("2029", "year:2029:2", "year:2029-07")


def _override(form, key, value):
    if form == "public":
        # Beside its reported twin the public amount stays visible: a final
        # override.
        return {
            "social_security_retirement": {key: value},
            "social_security_retirement_reported": {key: value},
        }
    return {"social_security_retirement_base": {key: value}}


@pytest.mark.parametrize("switch", [False, True])
@pytest.mark.parametrize("where", ["same_person", "other_person"])
@pytest.mark.parametrize("value", [26_000, -100])
@pytest.mark.parametrize("key", OVERRIDE_KEYS)
@pytest.mark.parametrize("form", ["public", "base"])
def test_a_household_final_override_beside_data_year_inputs_raises(
    form, key, value, where, switch, switched_system
):
    """Core pays a stored override, and the zero it fills in for a person
    who stores none, without the projection or its checks. Beside a
    data-year input stored for any period, a stored override raises as it
    is calculated, whatever its value, key or person, and whatever the
    switch, and so does a direct read of a stored base. With the switch on,
    the projection's indicator raises too."""
    override = _override(form, key, value)
    if where == "same_person":
        people = {"p": {**override, **DATA_YEAR_ONLY}}
    else:
        people = {"p": override, "q": DATA_YEAR_ONLY}
    simulation = _household(people, switch, switched_system)
    with pytest.raises(ValueError, match=f"{BESIDE_DATA_YEAR}|{MULTI_YEAR_MESSAGE}"):
        simulation.calculate("social_security_retirement", key)
    if form == "base":
        # A direct read of the stored base raises too.
        simulation = _household(people, switch, switched_system)
        with pytest.raises(ValueError, match=BESIDE_DATA_YEAR):
            simulation.calculate("social_security_retirement_base", key)
    if switch and key == "2029":
        simulation = _household(people, switch, switched_system)
        with pytest.raises(ValueError, match=BESIDE_DATA_YEAR):
            simulation.calculate(
                "social_security_retirement_projected_from_data_year", 2029
            )


@pytest.mark.parametrize("switch", [False, True])
@pytest.mark.parametrize("key", OVERRIDE_KEYS)
@pytest.mark.parametrize("form", ["public", "base"])
def test_a_household_final_override_without_data_year_inputs_pays_as_before(
    form, key, switch, switched_system
):
    """Without data-year inputs a stored override pays as before, the zero
    core fills in for the other person included. With the switch on, one
    for two years raises, since it pays without the projection in each year
    it spans."""
    people = {"p": _override(form, key, 26_000), "q": {}}
    simulation = _household(people, switch, switched_system)
    if switch and key == "year:2029:2":
        with pytest.raises(ValueError, match=MULTI_YEAR_MESSAGE):
            simulation.calculate("social_security_retirement", key)
        return
    paid = simulation.calculate("social_security_retirement", key)
    assert paid.tolist() == pytest.approx([26_000, 0])


def test_an_abolished_household_override_is_not_checked():
    """Core pays an abolished variable's default before any stored value
    (``Simulation._calculate``), so a base abolished for 2029 pays nothing
    beside data-year inputs and raises nothing, as on main."""
    from policyengine_core.reforms import Reform

    from policyengine_us import Simulation

    abolish_base = Reform.from_dict(
        {
            "gov.abolitions.social_security_retirement_base": {
                "2029-01-01.2029-12-31": True
            }
        },
        country_id="us",
    )
    people = {"p": {"social_security_retirement_base": {2029: 100}, **DATA_YEAR_ONLY}}
    simulation = Simulation(situation=situation(people), reform=abolish_base)
    assert simulation.calculate("social_security_retirement", 2029).tolist() == [0]


def test_a_household_override_reaching_past_9999_pays_as_before():
    """Core reads no parameter after 9999. A public amount and its twin
    stored for 9999 and 10000 pay as on main with the switch off: the
    multi-year check reads the switch up to 9999 only."""
    from policyengine_us import Simulation

    people = {"p": _override("public", "year:9999:2", 26_000)}
    simulation = Simulation(situation=situation(people))
    paid = simulation.calculate("social_security_retirement", "year:9999:2")
    assert paid.tolist() == pytest.approx([26_000])


@pytest.mark.parametrize(
    "key, last",
    [
        # Core can hold this key for a variable whose input handler stores
        # exact keys, but its end is a date past 9999, which Python cannot
        # build. (The benefit base divides its input by period, and core
        # refuses the mid-month year that makes.)
        ("day:9999-12-31:2", 9999),
        ("year:9999:2", 9999),
        ("year:9999", 9999),
        ("year:2029:2", 2030),
        ("year:2029-07", 2030),
        ("month:2029-12:2", 2030),
        ("2029", 2029),
    ],
)
def test_the_last_year_a_period_touches_stops_at_9999(key, last):
    """The multi-year check reads the switch for each calendar year a period
    touches. A period that ends after 9999 ends in 9999 for it, and any
    other ends in the year of its last day."""
    from policyengine_core.periods import period as to_period

    from policyengine_us.tools.social_security.data_year_projection import (
        _last_year,
    )

    assert _last_year(to_period(key)) == last


def test_an_abolished_multi_year_base_pays_the_default_with_the_switch_on(
    switched_system,
):
    """Core pays an abolished base's default before its stored value, so a
    base stored for 2029 and 2030 and abolished for them pays zero with the
    switch on, as a direct read of the base does. Without the abolition the
    same base raises."""
    from policyengine_core.reforms import Reform

    from policyengine_us import Simulation
    from policyengine_us.system import CountryTaxBenefitSystem, system

    switch = "gov.simulation.project_reported_social_security_retirement"
    abolished = Reform.from_dict(
        {
            switch: {"2024-01-01.2100-12-31": True},
            "gov.abolitions.social_security_retirement_base": {
                "2029-01-01.2030-12-31": True
            },
        },
        country_id="us",
    )
    # Derived from the shared default system where that gives the same
    # result, as the module's switched-on system is.
    if system.can_derive_reform_systems():
        abolished_system = system.derive_reform_system(abolished)
    else:
        abolished_system = CountryTaxBenefitSystem(reform=abolished)
    people = {"p": _override("base", "year:2029:2", 26_000)}
    simulation = Simulation(
        situation=situation(people), tax_benefit_system=abolished_system
    )
    paid = simulation.calculate("social_security_retirement", "year:2029:2")
    assert paid.tolist() == pytest.approx([0])
    simulation = _household(people, True, switched_system)
    with pytest.raises(ValueError, match=MULTI_YEAR_MESSAGE):
        simulation.calculate("social_security_retirement", "year:2029:2")


def test_a_dataset_column_for_a_neutralized_base_is_no_override(monkeypatch):
    """Core stores no input for a neutralized variable, so a dataset that
    sets a base column beside data-year inputs, in a system that neutralizes
    the base, raises nothing as it loads: core ignores the column and pays
    the default. The base is marked neutralized for this test only, on the
    variable core's holder and the checks read, rather than by building a
    whole reformed system."""
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation({"p": {}}))
    base = simulation.tax_benefit_system.get_variable("social_security_retirement_base")
    assert simulation.get_holder("social_security_retirement_base").variable is base
    monkeypatch.setattr(base, "is_neutralized", True)
    # Mark the simulation as running over a dataset, as policyengine.py does
    # before it sets each column.
    simulation.is_over_dataset = True
    for name, value in (
        ("social_security_retirement_data_year", 2024.0),
        ("social_security_retirement_data_year_reported", 20_000.0),
    ):
        simulation.set_input(name, 2029, np.array([value]))
    with pytest.warns(Warning, match="neutralized"):
        simulation.set_input("social_security_retirement_base", 2029, np.array([100.0]))
    assert simulation.calculate("social_security_retirement_base", 2029).tolist() == [0]


@pytest.mark.parametrize("twin_state", ("stored", "neutralized", "ended"))
@pytest.mark.parametrize("public_first", (True, False))
def test_a_twin_core_ignores_forms_no_pair_as_a_dataset_loads(
    twin_state, public_first, switched_system, monkeypatch
):
    """While a dataset loads, a public amount is a final override only beside
    its reported twin. With the switch on the pair raises in either column
    order. Core stores nothing for a neutralized twin, or for one set for a
    period after the variable's end, so then neither order raises."""
    from policyengine_us import Simulation
    from policyengine_us.tools.social_security_inputs import (
        _initial_social_security_writes,
    )

    simulation = Simulation(
        situation=situation({"p": {}}), tax_benefit_system=switched_system
    )
    name = "social_security_retirement_reported"
    twin = simulation.tax_benefit_system.get_variable(name)
    assert simulation.get_holder(name).variable is twin
    if twin_state == "neutralized":
        monkeypatch.setattr(twin, "is_neutralized", True)
    elif twin_state == "ended":
        monkeypatch.setattr(twin, "end", date(2028, 12, 31))
    simulation.is_over_dataset = True
    columns = ["social_security_retirement", name]
    if not public_first:
        columns.reverse()

    def load():
        for column in columns:
            if column == name and twin_state == "neutralized":
                with pytest.warns(Warning, match="neutralized"):
                    simulation.set_input(column, 2029, np.array([20_000.0]))
            else:
                simulation.set_input(column, 2029, np.array([20_000.0]))

    token = _initial_social_security_writes.set({})
    try:
        if twin_state == "stored":
            with pytest.raises(ValueError, match="final override"):
                load()
        else:
            load()
    finally:
        _initial_social_security_writes.reset(token)


@pytest.mark.parametrize("claim_months, covered", [(755, True), (756, False)])
def test_a_claim_up_to_the_last_month_of_the_year_of_age_is_covered(
    claim_months, covered, switched_system
):
    """A record aged 62 in whole years is at most 62 years and 11 months
    old, 755 months, so a supplied claim at 755 months can have been made
    and the record is projected. One at 756 months cannot, so the record is
    not covered and, stored only in data-year form, raises."""
    people = {
        "p": {
            **DATA_YEAR_ONLY,
            "age": {2029: 62},
            "social_security_retirement_claim_age_months": {2029: claim_months},
        }
    }
    simulation = _household(people, True, switched_system)
    if covered:
        assert simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        ).tolist() == [True]
    else:
        with pytest.raises(ValueError, match="does not cover them"):
            simulation.calculate("social_security_retirement", 2029)


@pytest.mark.parametrize(
    "link, projected", [("", True), ("p", False)], ids=["no_link", "link"]
)
def test_a_worker_link_in_text_links_a_record(link, projected, switched_system):
    """An empty link is no link, so the record is projected; a link to a
    person takes it out of the projection, as the levers read it."""
    simulation = _household({"p": DATA_YEAR_ONLY}, True, switched_system)
    simulation.set_input(
        "social_security_retirement_worker_id", 2029, np.array([link], dtype=object)
    )
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [projected]


@pytest.mark.parametrize(
    "link",
    [None, np.nan, 7, b"", b"p", b"\xff"],
    ids=["none", "nan", "number", "empty_bytes", "bytes", "invalid_bytes"],
)
@pytest.mark.parametrize("record", ["data_year", "public_only"])
def test_a_worker_link_that_is_not_text_raises(link, record, switched_system):
    """A missing value, a number or bytes (as an h5 file returns text)
    cannot show whether a record is linked, and would compare as a link,
    silently taking the record out of the projection or, for a record
    stored only in public form, out of the check that it has a data year.
    The levers read links only as text, so bytes raise there too. With the
    switch on, each raises for any record."""
    inputs = (
        DATA_YEAR_ONLY
        if record == "data_year"
        else {"social_security_retirement_reported": {2029: 20_000}}
    )
    simulation = _household({"p": inputs}, True, switched_system)
    simulation.set_input(
        "social_security_retirement_worker_id", 2029, np.array([link], dtype=object)
    )
    with pytest.raises(ValueError, match="worker_id that is not text"):
        simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        )


INVALID_SIBLING_AMOUNT = "negative or non-finite survivor, dependent or disability"


@pytest.mark.parametrize(
    "inputs",
    [
        {"social_security_survivors_reported": {2029: -1}},
        {"social_security_dependents_reported": {2029: float("inf")}},
        {"social_security_disability_base": {2029: -1}},
        # A negative amount in the data year would leave the record unmixed
        # there, to be projected. The zero for 2029 stops core carrying it
        # into the scoring year, so only the data year's check can raise.
        {"social_security_survivors_reported": {2024: -1, 2029: 0}},
    ],
    ids=["reported", "infinite", "stored_base", "in_the_data_year"],
)
def test_a_negative_sibling_amount_on_a_record_with_a_data_year_raises(
    inputs, switched_system
):
    """A negative or non-finite survivor, dependent or disability amount
    would compare as no benefit and leave the record unmixed, so a record
    with a data year raises for one."""
    simulation = _household({"p": {**DATA_YEAR_ONLY, **inputs}}, True, switched_system)
    year = 2024 if 2024 in next(iter(inputs.values())) else 2029
    with pytest.raises(ValueError, match=f"{INVALID_SIBLING_AMOUNT} amount for {year}"):
        simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        )


def test_a_negative_sibling_amount_without_a_data_year_is_not_checked(
    switched_system,
):
    """The check covers records with a data year only: a record without one
    is not projected, and its amounts pay as on main. Its neighbour with a
    data year is projected."""
    people = {
        "p": DATA_YEAR_ONLY,
        "q": {"social_security_survivors_reported": {2029: -1}},
    }
    simulation = _household(people, True, switched_system)
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [True, False]


@pytest.mark.parametrize(
    "name, supplied",
    [
        ("social_security_retirement_entitlement_year", {2029: -1}),
        ("ss_calculator_death_year", {"eternity": -1}),
    ],
)
def test_a_negative_calendar_year_input_is_guarded(name, supplied, switched_system):
    """The levers take any nonzero year as supplied, so a negative one on a
    fixed-age record from an earlier data year raises, as a positive one
    does."""
    simulation = _household(
        {"p": {**DATA_YEAR_ONLY, name: supplied}}, True, switched_system
    )
    with pytest.raises(ValueError, match="calendar-year input in 2029"):
        simulation.calculate(
            "social_security_retirement_projected_from_data_year", 2029
        )


def test_a_negative_worker_eligibility_year_counts_as_supplied(switched_system):
    """The levers take any nonzero year as supplied, so a negative worker
    eligibility year takes a record out of the projection, as a positive one
    does. The record's age advances by the years since its data year, so its
    cohort does not move and the calendar-year guard does not apply."""
    people = {
        "p": {
            **DATA_YEAR_ONLY,
            "social_security_retirement_data_year_age": {2029: 65},
            "social_security_retirement_worker_eligibility_year": {2029: -1},
        }
    }
    simulation = _household(people, True, switched_system)
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [False]


PROJECTION_OUTPUT = "an output of the Social Security"


@pytest.mark.parametrize("name", sorted(PROJECTION_OUTPUTS))
def test_a_household_may_not_store_a_projection_output(name, switched_system):
    """A stored output would replace the formula that projects and checks
    the record. It raises as it is calculated, whatever the switch."""
    value = switched_system.variables[name].value_type(1)
    for switch in (False, True):
        simulation = _household(
            {"p": {name: {2029: value}, **DATA_YEAR_ONLY}}, switch, switched_system
        )
        with pytest.raises(ValueError, match=PROJECTION_OUTPUT):
            simulation.calculate(name, 2029)


@pytest.mark.parametrize(
    "people",
    [
        {"p": {**DATA_YEAR_ONLY, "social_security_retirement_projected": {2029: 0}}},
        {
            "p": {
                "social_security_retirement_projected_from_data_year": {2029: True},
                "social_security_retirement_base": {2029: 100},
                "social_security_retirement_pia_ratio_factor": {2029: 1.25},
            }
        },
    ],
    ids=["projected_amount_of_zero", "projected_indicator_beside_a_stored_base"],
)
def test_a_stored_projection_output_cannot_change_what_a_household_pays(
    people, switched_system
):
    """A projected amount of zero for a record the projection pays, or a
    projected indicator that would set a stored base's PIA-ratio factor to
    one, raises as the benefit reads it."""
    simulation = _household(people, True, switched_system)
    with pytest.raises(ValueError, match=PROJECTION_OUTPUT):
        simulation.calculate("social_security_retirement", 2029)


@pytest.mark.parametrize(
    "stored_on_branch",
    [
        {"social_security_retirement_data_year": [0, 2024]},
        {"social_security_retirement_data_year_reported": [0, 20_000]},
        {
            "social_security_retirement_data_year": [0, 2024],
            "social_security_retirement_data_year_reported": [0, 20_000],
        },
    ],
    ids=["data_year_on_the_branch", "amount_on_the_branch", "both_on_the_branch"],
)
def test_a_branch_rechecks_a_household_override_after_storing_data_year_inputs(
    stored_on_branch,
):
    """A base stored for one person pays where no data-year input is stored.
    A branch that then stores a data-year input for another person drops
    that result and raises for the stored base."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation=situation(
            {
                "override": {"social_security_retirement_base": {2029: 100}},
                "other": {},
            }
        )
    )
    assert simulation.calculate("social_security_retirement", 2029).tolist() == (
        pytest.approx([100, 0])
    )
    branch = simulation.get_branch("household_override")
    for name, values in stored_on_branch.items():
        branch.set_input(name, 2029, np.array(values, dtype=float))
    with pytest.raises(ValueError, match=BESIDE_DATA_YEAR):
        branch.calculate("social_security_retirement", 2029)


CARRIED = "which core carries forward"


@pytest.mark.parametrize(
    "inputs",
    [
        {
            "social_security_retirement_data_year": {2024: 2024, 2029: 2025},
            "social_security_retirement_data_year_reported": {2024: 20_000},
        },
        {
            "social_security_retirement_data_year": {2026: 2024, 2029: 2025},
            "social_security_retirement_data_year_reported": {2026: 20_000},
        },
        {
            "social_security_retirement_data_year": {2029: 2025},
            "social_security_retirement_data_year_reported": {2029: 20_000},
            "social_security_retirement_data_year_age": {2024: 66},
        },
        {
            "social_security_retirement_data_year": {2026: 2024},
            "social_security_retirement_data_year_reported": {2025: 20_000},
        },
        {
            # A zero keeps the record on the reported route, so it belongs
            # to its own year's report too.
            "social_security_retirement_data_year": {2026: 2024, 2029: 2025},
            "social_security_retirement_data_year_reported": {2026: 0},
        },
        {
            "social_security_retirement_data_year": {2026: 2024},
            "social_security_retirement_data_year_reported": {2026: 20_000},
            "social_security_retirement_data_year_age": {2025: 66},
        },
    ],
    ids=[
        "amount_from_before_the_data_year",
        "amount_from_a_year_with_another_data_year",
        "age_from_before_the_data_year",
        "amount_from_a_year_without_a_data_year",
        "zero_amount_from_a_year_with_another_data_year",
        "age_from_a_year_without_a_data_year",
    ],
)
def test_a_carried_data_year_input_belongs_to_its_own_years_report(
    inputs, switched_system
):
    """Core carries the latest earlier input of the data-year amount or age
    into the scoring year. That input describes the report its own year
    gives, so it cannot predate the data year, and its own year must give
    the record the scoring year's data year: a year with no data year, or
    another one, raises, for a zero amount too."""
    simulation = _household({"p": inputs}, True, switched_system)
    with pytest.raises(ValueError, match=CARRIED):
        simulation.calculate("social_security_retirement", 2029)


def test_a_data_year_amount_stored_for_its_data_year_is_carried(switched_system):
    """The control: an amount and data year stored for the data year itself
    are carried into the scoring year and projected."""
    inputs = {
        "social_security_retirement_data_year": {2024: 2024},
        "social_security_retirement_data_year_reported": {2024: 20_000},
    }
    simulation = _household({"p": inputs}, True, switched_system)
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [True]


def test_a_filled_in_amount_carried_to_a_person_follows_their_data_year(
    switched_system,
):
    """Core fills a person's entry with zero where another person stores an
    input. A person whose data year is not stored for 2024 reads the zero
    filled in for 2024 from a year that gives them no data year, and raises.
    One whose data year is stored for 2024 too keeps that zero as their
    data-year amount and stays on the reported route, as with any zero."""
    reporter = {
        "social_security_retirement_data_year": {2024: 2024, 2029: 2024},
        "social_security_retirement_data_year_reported": {2024: 20_000},
    }
    later_tag = {"social_security_retirement_data_year": {2029: 2024}}
    simulation = _household({"p": reporter, "q": later_tag}, True, switched_system)
    with pytest.raises(ValueError, match=CARRIED):
        simulation.calculate("social_security_retirement", 2029)
    both_tags = {"social_security_retirement_data_year": {2024: 2024, 2029: 2024}}
    simulation = _household({"p": reporter, "q": both_tags}, True, switched_system)
    assert simulation.calculate(
        "social_security_retirement_projected_from_data_year", 2029
    ).tolist() == [True, False]
