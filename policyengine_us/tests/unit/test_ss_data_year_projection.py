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
  household situation, a dataset extended from its data year, and a year file
  for the scoring year that holds only the data-year inputs. Each is checked
  against amounts from an independent calculation. Extension carries the
  data-year amount unchanged.
- A record with inconsistent or incomplete data-year inputs, or one the
  projection must pay and cannot, fails rather than paying zero or one of two
  amounts. YAML cases cannot expect an error.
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


def single_year(year, person_columns):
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
        household=pd.DataFrame({"household_id": ids, "household_weight": 1.0}),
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
        dataset=single_year(2026, DATA_YEAR_COLUMNS),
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
    for route in (from_data_year, year_file, situation):
        assert values(route, "social_security_retirement", 2026) == pytest.approx(
            EXPECTED_2026, abs=0.01
        )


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
    ],
    ids=[
        "both_forms_in_a_year_file",
        "both_forms_in_a_year_file_switch_off",
        "different_amount_in_the_data_year",
        "neighbour_does_not_clear",
        "amount_without_year",
        "negative_amount",
        "negative_year",
        "switch_off",
        "not_projected",
        "mixed_in_data_year_form",
        "data_year_after_scoring_year",
        "claim_age_after_data_year_age",
        "covered_without_data_year",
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
