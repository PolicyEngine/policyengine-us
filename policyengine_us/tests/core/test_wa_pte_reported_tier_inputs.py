"""Check that Washington's reported tier follows branch inputs and reforms.

The tier uses a disability, veteran or county fact as entered, and otherwise
infers the first two from the assessment year. YAML cases cover those rules in
one simulation. They can't enter a fact on a branch after its parent has
calculated the tier, or change how a fact is inferred.
"""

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
