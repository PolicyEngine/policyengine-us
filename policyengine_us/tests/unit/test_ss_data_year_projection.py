"""Data-year projection of reported retirement benefits: what YAML cannot test.

The YAML cases in tests/policy/baseline/gov/ssa/ss check projected amounts
against an independent calculation. These tests check what a YAML
case cannot:

- Under current law, the forward claiming factor built from the full
  retirement age and delayed-credit parameters equals the statutory factor
  that converts the data-year amount. That equality makes the projection
  return the reported amount in its data year for every cohort and claim age,
  not just those the YAML cases cover. It reads two parameter files, not the
  model.
- The switch is off at every date, so no year projects by default.
- The same records give the same amounts on every route into the model: a
  household situation, a dataset extended from its data year, a year file
  for the scoring year that holds only the data-year inputs, a multi-year
  dataset, and an annual family as policyengine.py loads one (the base year,
  then year files with every earlier year as history). Each is checked
  against amounts from an independent calculation. Extension carries the
  data-year amount unchanged, and a dataset that holds the data year pays its
  public amount with the switch off.
- A record with inconsistent or incomplete data-year inputs, or one the
  projection must pay and cannot, fails rather than paying zero or one of two
  amounts. So does a fixed-age record from an earlier data year that carries
  any calendar-year input the Social Security levers read, each checked on
  its own, and a dataset run that would project into a year not marked
  reweighted. YAML cases cannot expect an error.
"""

from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from policyengine_core.parameters import load_parameter_file

from policyengine_us.tools.social_security.data_year_projection import (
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


AGES = [62, 70, 85]
# Independent calculation (the formulas in the YAML file's header) for a
# 20,000 benefit in 2024 at a fixed age, projected to 2026.
EXPECTED_2026 = [21_900.25, 21_549.22, 21_884.68]
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")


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


def single_year(year, person_columns, reweighted=False):
    """One year of the three records. ``reweighted`` marks a projected year
    whose weights were reweighted, as the projection requires on datasets."""
    from policyengine_us.data import USSingleYearDataset

    ids = list(range(1, len(AGES) + 1))
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "age": AGES,
                **{f"person_{entity}_id": ids for entity in GROUP_ENTITIES},
                **person_columns,
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": 1.0,
                **({"projected_year_reweighted": True} if reweighted else {}),
            }
        ),
        **{
            entity: pd.DataFrame({f"{entity}_id": ids}) for entity in GROUP_ENTITIES[1:]
        },
        time_period=year,
    )


DATA_YEAR_COLUMNS = {
    "social_security_retirement_data_year": [2024] * len(AGES),
    "social_security_retirement_data_year_reported": [20_000.0] * len(AGES),
}


def test_every_route_projects_the_same_amounts_from_the_data_year(switched_system):
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset
    from policyengine_us.system import system

    assert (
        system.variables["social_security_retirement_data_year_reported"].uprating
        is None
    )

    def values(sim, name, year):
        return np.asarray(sim.calculate(name, year))

    # A dataset extended from 2024 that stores each record's public amount and
    # its data-year inputs. Extension uprates the public amount and carries
    # the data-year amount unchanged; the projection starts from the latter.
    extended = extend_single_year_dataset(
        single_year(
            2024,
            {
                "social_security_retirement": [20_000.0] * len(AGES),
                **DATA_YEAR_COLUMNS,
            },
        ),
        end_year=2026,
        system=system,
    )
    from_data_year = Microsimulation(dataset=extended, reform=switch_on())
    # Extended years are not reweighted, so extension never marks them; the
    # test marks 2026 here, as a reweighted year file would.
    from_data_year.set_input(
        "projected_year_reweighted", 2026, np.ones(len(AGES), dtype=bool)
    )
    assert list(
        values(from_data_year, "social_security_retirement_data_year_reported", 2026)
    ) == [20_000] * len(AGES)
    assert values(from_data_year, "social_security_retirement", 2024) == pytest.approx(
        [20_000] * len(AGES), abs=0.01
    )
    assert all(
        values(
            from_data_year, "social_security_retirement_projected_from_data_year", 2026
        )
    )
    # The public amount moved with per-capita growth, so a projection that
    # started from it would not match the independent values below.
    reported_2026 = values(from_data_year, "social_security_retirement_reported", 2026)
    assert all(reported_2026 > 20_000 + 1)

    # A year file for 2026, as policyengine.py builds one, holds no input for
    # earlier years, so it carries only the data-year inputs.
    year_file = Microsimulation(
        dataset=single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
        reform=switch_on(),
        dataset_end_year=2026,
    )

    # The same records as a household situation.
    situation = Simulation(
        situation={
            "people": {
                f"p{i}": {
                    "age": {2026: age},
                    "social_security_retirement_data_year": {2026: 2024},
                    "social_security_retirement_data_year_reported": {2026: 20_000},
                }
                for i, age in enumerate(AGES)
            },
            "households": {"h": {"members": [f"p{i}" for i in range(len(AGES))]}},
        },
        tax_benefit_system=switched_system,
    )

    # A multi-year dataset whose years each store a public amount beside the
    # data-year inputs, as reweighted years would; and an annual family as
    # policyengine.py loads one, the base year file and then year files that
    # hold only the data-year inputs, with every earlier year as history.
    def multi_year():
        return USMultiYearDataset(
            datasets=[
                single_year(
                    year,
                    {
                        "social_security_retirement": [amount] * len(AGES),
                        **DATA_YEAR_COLUMNS,
                    },
                    reweighted=year > 2024,
                )
                for year, amount in (
                    (2024, 20_000.0),
                    (2025, 21_000.0),
                    (2026, 22_000.0),
                )
            ]
        )

    def family():
        return USMultiYearDataset(
            datasets=[
                single_year(
                    2024,
                    {
                        "social_security_retirement": [20_000.0] * len(AGES),
                        **DATA_YEAR_COLUMNS,
                    },
                ),
                single_year(2025, DATA_YEAR_COLUMNS, reweighted=True),
                single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
            ]
        )

    routes = [from_data_year, year_file, situation]
    routes += [
        Microsimulation(dataset=d(), reform=switch_on()) for d in (multi_year, family)
    ]
    for route in routes:
        assert values(route, "social_security_retirement", 2026) == pytest.approx(
            EXPECTED_2026, abs=0.01
        )
    # Both hold the data year, so with the switch off each pays its public
    # amount rather than raising: the multi-year dataset its 2026 amount, the
    # family its 2024 amount grown as extension grows it.
    off = Microsimulation(dataset=multi_year())
    assert values(off, "social_security_retirement", 2026) == pytest.approx(
        [22_000] * len(AGES), abs=0.01
    )
    off = Microsimulation(dataset=family())
    assert values(off, "social_security_retirement", 2026) == pytest.approx(
        reported_2026, abs=0.01
    )


@pytest.mark.parametrize(
    "case, year, message",
    [
        ("no_reweighted_year", 2026, "does not declare 2026 reweighted"),
        ("marker_carried_by_extension", 2027, "does not declare 2027 reweighted"),
        ("marker_past_last_year", 2026, "does not declare 2026 reweighted"),
        (
            "public_amount_in_a_year_file",
            2026,
            "covers but no social_security_retirement_data_year",
        ),
        ("carried_birth_year", 2026, "calendar-year input in 2026"),
    ],
)
def test_projected_year_datasets_fail_closed(case, year, message):
    """With the switch on, a dataset that would project records from an
    earlier data year must declare the scoring year reweighted. The marker
    holds only for a year whose file sets it: extension does not copy it into
    generated years, and a multi-year dataset does not carry it past its last
    year. A year file for t with a public amount Stage 1 covers and no
    data-year inputs raises. Whatever the switch, a fixed-age record from an
    earlier data year must not carry a calendar year: here extension carries
    the base year's birth_year into 2026."""
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset

    public = {"social_security_retirement": [20_000.0] * len(AGES)}
    if case == "no_reweighted_year":
        sim = Microsimulation(
            dataset=single_year(2026, DATA_YEAR_COLUMNS),
            reform=switch_on(),
            dataset_end_year=2026,
        )
    elif case == "marker_carried_by_extension":
        sim = Microsimulation(
            dataset=single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
            reform=switch_on(),
            dataset_end_year=2027,
        )
    elif case == "marker_past_last_year":
        sim = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(2024, {**public, **DATA_YEAR_COLUMNS}),
                    single_year(2025, DATA_YEAR_COLUMNS, reweighted=True),
                ]
            ),
            reform=switch_on(),
        )
    elif case == "public_amount_in_a_year_file":
        sim = Microsimulation(
            dataset=single_year(2026, public, reweighted=True),
            reform=switch_on(),
            dataset_end_year=2026,
        )
    else:
        sim = Microsimulation(
            dataset=single_year(
                2024,
                {
                    **public,
                    "birth_year": [2024 - age for age in AGES],
                    **DATA_YEAR_COLUMNS,
                },
            ),
            dataset_end_year=2026,
        )
    with pytest.raises(ValueError, match=message):
        sim.calculate("social_security_retirement", year)


DATA_YEAR_ONLY = {
    "social_security_retirement_data_year": {2029: 2024},
    "social_security_retirement_data_year_reported": {2029: 20_000},
}
DIFFERENT_PUBLIC_AMOUNT = "and a different public amount for 2029"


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
            "^1 records hold ",
        ),
        (
            {"p": {"social_security_retirement_data_year_reported": {2029: 20_000}}},
            False,
            "amount without social_security_retirement_data_year",
        ),
        (
            # The amount reported in 2024 is one number in every year.
            {
                "p": {
                    "age": {2024: 65, 2029: 70},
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
            "data years nonnegative",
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
        "switch_off",
        "not_projected",
        "mixed_in_data_year_form",
        "data_year_after_scoring_year",
        "claim_age_after_data_year_age",
        "covered_without_data_year",
        "birth_year_in_a_projected_year",
        "entitlement_year_in_a_projected_year",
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

    values = np.array(
        ["1954-03-01", "", "  ", None, float("nan"), b"", b"1960-01-02"],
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
    ]
