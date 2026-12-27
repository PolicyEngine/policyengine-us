"""Check that Washington's reported tier follows branch inputs and reforms.

The tier uses a disability, veteran or county fact as entered, and otherwise
infers the first two from the assessment year. YAML cases cover those rules in
one simulation. They can't enter a fact on a branch after its parent has
calculated the tier, or change how a fact is inferred.

The reported income and frozen valuation count only for the years they are
entered for. YAML cases cover consecutive years. These tests enter the missing
report on a branch, enter one for a span of years, and calculate it in a reform.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.model_api import *
from policyengine_us.system import system as SYSTEM

VETERAN = {
    "veterans_benefits": {2024: 40_000},
    "is_fully_disabled_service_connected_veteran": {2024: True},
}
DISABILITY_BENEFITS = {"social_security_disability": {2024: 12_000}}


def situation(people, county_fips="53033"):
    return {
        "people": {
            name: {"age": {2025: 50}, **facts} for name, facts in people.items()
        },
        "tax_units": {
            f"{name}_tax_unit": {
                "members": [name],
                "wa_pte_owner_occupant": {2025: True},
                # King County's Tier 1 ceiling.
                "wa_pte_reported_combined_disposable_income": {2025: 60_000},
                "wa_pte_assessor_approved_value": {2025: 200_000},
            }
            for name in people
        },
        "households": {
            f"{name}_household": {
                "members": [name],
                "state_code": {2025: "WA"},
                "county_fips": {2025: county_fips},
            }
            for name in people
        },
    }


@pytest.mark.parametrize(
    "facts, county_fips, variable, value, parent_tier, branch_tier",
    [
        (
            DISABILITY_BENEFITS,
            "53033",
            "wa_pte_retired_due_to_disability",
            False,
            1,
            0,
        ),
        ({}, "53033", "wa_pte_retired_due_to_disability", True, 0, 1),
        (VETERAN, "53033", "is_veteran", False, 1, 0),
        (
            VETERAN,
            "53033",
            "wa_pte_receives_va_disability_compensation",
            False,
            1,
            0,
        ),
        (VETERAN, "53033", "wa_pte_va_total_disability_rating", False, 1, 0),
        (DISABILITY_BENEFITS, "", "county", "KING_COUNTY_WA", 0, 1),
    ],
)
def test_fact_entered_on_a_branch_replaces_the_parents_tier(
    facts, county_fips, variable, value, parent_tier, branch_tier
):
    simulation = Simulation(
        situation=situation({"owner": facts}, county_fips), tax_benefit_system=SYSTEM
    )
    assert simulation.calculate("wa_pte_reported_tier", 2025).tolist() == [parent_tier]
    branch = simulation.get_branch("entered")
    branch.set_input(variable, 2025, np.array([value]))
    assert branch.calculate("wa_pte_reported_tier", 2025).tolist() == [branch_tier]


def test_reforms_to_inferred_facts_reach_the_reported_tier():
    class wa_pte_retired_due_to_disability(Variable):
        def formula(person, period, parameters):
            return person("is_disabled", period)

    class reform(Reform):
        def apply(self):
            self.update_variable(wa_pte_retired_due_to_disability)
            self.neutralize_variable("wa_pte_receives_va_disability_compensation")

    simulation = Simulation(
        situation=situation(
            {
                "disabled": {"is_disabled": {2025: True}},
                "benefits_only": {
                    **DISABILITY_BENEFITS,
                    "is_disabled": {2025: False},
                },
                "veteran": {**VETERAN, "is_disabled": {2025: False}},
            }
        ),
        reform=reform,
    )
    # The reform tests is_disabled instead of benefits, and removes the
    # inferred VA compensation. Without it the tiers are [0, 1, 1].
    assert simulation.calculate("wa_pte_reported_tier", 2025).tolist() == [1, 0, 0]


def claim(**reports):
    """An owner who meets the other tests for 2025 and 2026, with the income
    and valuation reports given."""
    disabled = {"wa_pte_retired_due_to_disability": {2025: True, 2026: True}}
    inputs = situation({"owner": disabled})
    inputs["tax_units"]["owner_tax_unit"].update(reports)
    inputs["households"]["owner_household"]["state_code"][2026] = "WA"
    return inputs


@pytest.mark.parametrize(
    "variable, earlier, entered",
    [
        ("wa_pte_reported_combined_disposable_income", 60_000, 0),
        ("wa_pte_assessor_approved_value", 200_000, 200_000),
    ],
)
def test_report_entered_on_a_branch_replaces_the_missing_one(
    variable, earlier, entered
):
    simulation = Simulation(
        situation=claim(**{variable: {2024: earlier}}), tax_benefit_system=SYSTEM
    )
    exempt = "wa_pte_additional_regular_tax_exempt_assessed_value"
    assert simulation.calculate(exempt, 2025).tolist() == [0]
    branch = simulation.get_branch("entered")
    branch.set_input(variable, 2025, np.array([entered]))
    # $200,000 x 60%. The parent supplies the other report.
    assert branch.calculate(exempt, 2025).tolist() == [120_000]


def test_report_entered_for_a_span_of_years_counts_for_those_years_only():
    simulation = Simulation(
        situation=claim(
            wa_pte_reported_combined_disposable_income={"year:2024:2": 60_000},
            wa_pte_assessor_approved_value={"year:2024:3": 200_000},
        ),
        tax_benefit_system=SYSTEM,
    )
    tiers = [
        simulation.calculate("wa_pte_reported_tier", year).item()
        for year in (2025, 2026)
    ]
    assert tiers == [1, 0]


def test_reform_that_calculates_income_supplies_it_but_not_the_valuation():
    class wa_pte_reported_combined_disposable_income(Variable):
        def formula(tax_unit, period, parameters):
            return tax_unit("wa_pte_combined_disposable_income", period)

    class reform(Reform):
        def apply(self):
            self.update_variable(wa_pte_reported_combined_disposable_income)

    simulation = Simulation(
        situation=claim(wa_pte_reported_combined_disposable_income={2024: 60_000}),
        reform=reform,
    )
    # The owner has no income in either year. Only 2025 has a valuation.
    tiers = [
        simulation.calculate("wa_pte_reported_tier", year).item()
        for year in (2025, 2026)
    ]
    assert tiers == [1, 0]
