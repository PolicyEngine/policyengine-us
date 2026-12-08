"""Data-year projection of reported retirement benefits: what YAML cannot test.

The YAML cases in tests/policy/baseline/gov/ssa/ss check projected amounts
against an independent calculation. These tests check two things a household
situation cannot:

- Under current law, the forward claiming factor built from the full
  retirement age and delayed-credit parameters equals the statutory factor
  that converts the data-year amount. That equality makes the projection
  return the reported amount in its data year for every cohort and claim age,
  not just those the YAML cases cover. It reads two parameter files, not the
  model.
- A dataset extended from one data year, as a Microsimulation builds it, has a
  reported input in every year. The projection must still start from the
  data-year amount, not the per-capita uprated copy in a later year.
"""

from fractions import Fraction
from pathlib import Path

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


def test_an_extended_dataset_projects_from_its_data_year():
    from policyengine_core.reforms import Reform

    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USSingleYearDataset
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset
    from policyengine_us.system import system
    from policyengine_us.tools.social_security.data_year_projection import data_year

    group_entities = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
    ages = [62, 70, 85]
    single = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "age": ages,
                **{f"person_{entity}_id": [1, 2, 3] for entity in group_entities},
                "social_security_retirement": [20_000.0] * 3,
            }
        ),
        household=pd.DataFrame({"household_id": [1, 2, 3], "household_weight": 1.0}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2, 3]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2, 3]}),
        family=pd.DataFrame({"family_id": [1, 2, 3]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2, 3]}),
        time_period=2024,
    )
    switch = Reform.from_dict(
        {
            "gov.simulation.project_reported_social_security_retirement": {
                "2024-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )
    extended = extend_single_year_dataset(single, end_year=2026, system=system)
    simulation = Microsimulation(dataset=extended, reform=switch)
    assert data_year(simulation) == 2024

    def values(sim, name, year):
        return sim.calculate(name, year).values

    reported_2026 = values(simulation, "social_security_retirement_reported", 2026)
    assert reported_2026 == pytest.approx(
        [extended[2026].person["social_security_retirement"].iloc[0]] * 3, rel=1e-6
    )
    assert values(simulation, "social_security_retirement", 2024) == pytest.approx(
        [20_000] * 3, abs=0.01
    )
    assert all(
        values(simulation, "social_security_retirement_projected_from_data_year", 2026)
    )
    # The same records entered as a household situation with period-keyed
    # inputs, whose projections the YAML cases check independently.
    situation = Simulation(
        situation={
            "people": {
                f"p{i}": {
                    "age": {year: age for year in (2024, 2026)},
                    "social_security_retirement_reported": {2024: 20_000},
                }
                for i, age in enumerate(ages)
            },
            "households": {"h": {"members": [f"p{i}" for i in range(3)]}},
        },
        reform=switch,
    )
    expected = situation.calculate("social_security_retirement", 2026)
    assert values(simulation, "social_security_retirement", 2026) == pytest.approx(
        expected, abs=0.01
    )
    assert not values(simulation, "social_security_retirement", 2026) == pytest.approx(
        reported_2026, abs=1
    )
