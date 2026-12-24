"""A branch's first Oklahoma TANF input must reach SSP amounts already cached.

OAC 317:35-5-42(m)(2)(B) gives no allocation for a child who receives public
income-maintenance payments. A reported July grant therefore changes July
only. YAML loads inputs before it calculates, so this needs the Python API.
This belongs to Rest/core.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

YEAR = "2026"
JULY, AUGUST = "2026-07", "2026-08"


def situation(claimant, adult):
    """An SSI claimant, an ineligible adult and a child in a separate unit."""
    people = {"claimant": claimant, "adult": adult}
    people["child"] = {
        "age": {YEAR: 17},
        "person_id": {YEAR: 3},
        "parent_1_id": {YEAR: 2},
    }
    married = claimant["age"][YEAR] >= 18
    couple = (
        {"couple": {"members": ["claimant", "adult"]}}
        if married
        else {"one": {"members": ["claimant"]}, "two": {"members": ["adult"]}}
    )
    return {
        "people": people,
        "marital_units": {**couple, "child": {"members": ["child"]}},
        "families": {"family": {"members": list(people)}},
        "tax_units": {"filers": {"members": list(people)}},
        "spm_units": {
            "applicants": {"members": ["claimant", "adult"]},
            "child_only": {"members": ["child"]},
        },
        "households": {
            "home": {"members": list(people), "state_code": {YEAR: "OK"}},
        },
    }


SPOUSE = situation(
    {
        "age": {YEAR: 45},
        "person_id": {YEAR: 1},
        "meets_ssi_disability_criteria": {YEAR: True},
    },
    {
        "age": {YEAR: 43},
        "person_id": {YEAR: 2},
        "employment_income": {YEAR: 12_000},
    },
)
PARENT = situation(
    {
        "age": {YEAR: 9},
        "person_id": {YEAR: 1},
        "parent_1_id": {YEAR: 2},
        "meets_ssi_disability_criteria": {YEAR: True},
    },
    {
        "age": {YEAR: 40},
        "person_id": {YEAR: 2},
        "employment_income": {YEAR: 31_200},
    },
)


@pytest.mark.parametrize(
    "household, name, without_grant, with_grant",
    [
        # Appendix C-1, Schedule VIII.C allocates 498 for the child.
        (SPOUSE, "ok_ssp_spouse_child_allocation", [498] * 3, [0] * 3),
        # (2_600 - 498 - 85) / 2 - 994 = 14.50 and (2_600 - 85) / 2 - 994 = 263.50.
        (
            PARENT,
            "ok_ssp_unearned_income_deemed_from_ineligible_parent",
            [14.5, 0, 0],
            [263.5, 0, 0],
        ),
    ],
)
def test_first_grant_on_a_branch_changes_only_its_month(
    household, name, without_grant, with_grant
):
    simulation = Simulation(situation=household)

    def check(sim, july, august):
        np.testing.assert_allclose(sim.calculate(name, JULY), july, atol=0.01)
        np.testing.assert_allclose(sim.calculate(name, AUGUST), august, atol=0.01)

    check(simulation, without_grant, without_grant)
    branch = simulation.get_branch("july_grant")
    sibling = simulation.get_branch("no_grant")
    branch.set_input("ok_tanf", JULY, np.array([0, 100]))
    check(branch, with_grant, without_grant)
    check(simulation, without_grant, without_grant)
    check(sibling, without_grant, without_grant)
    branch.set_input("ok_tanf", JULY, np.array([0, 0]))
    check(branch, without_grant, without_grant)
