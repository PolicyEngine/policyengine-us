"""Maryland's 529 subtraction needs every role of a return whose flags name no filer.

A filer flag on one return stores false on a return without flags. If that
return also enters only some of its roles, nothing says who files it, so the
calculation stops. The YAML cases in md_529_filer_partial_entries.yaml cover
the amounts, but they can't expect an error.
"""

import pytest

from policyengine_us import Simulation

YEAR = 2026


def _simulation(couple_first, parent_flag=None):
    """A couple with both flags and one role, and a parent with a role alone."""
    couple = {
        "head": {
            "age": {YEAR: 40},
            "is_tax_unit_head": {YEAR: True},
            "tax_unit_role_input": {YEAR: "HEAD"},
            "investment_in_529_plan_indv": {YEAR: 1_500},
        },
        "spouse": {"age": {YEAR: 40}, "is_tax_unit_spouse": {YEAR: True}},
    }
    family = {
        "parent": {
            "age": {YEAR: 45},
            "tax_unit_role_input": {YEAR: "HEAD"},
            "investment_in_529_plan_indv": {YEAR: 2_500},
        },
        "child": {"age": {YEAR: 12}},
    }
    if parent_flag is not None:
        family["parent"]["is_tax_unit_head"] = {YEAR: parent_flag}
    returns = [(couple, "JOINT"), (family, "HEAD_OF_HOUSEHOLD")]
    if not couple_first:
        returns.reverse()
    return Simulation(
        situation={
            "people": {
                name: person for people, _ in returns for name, person in people.items()
            },
            "tax_units": {
                status.lower(): {
                    "members": list(people),
                    "filing_status": {YEAR: status},
                }
                for people, status in returns
            },
            "households": {
                f"{status.lower()}_home": {
                    "members": list(people),
                    "state_code": {YEAR: "MD"},
                }
                for people, status in returns
            },
        }
    )


@pytest.mark.parametrize("couple_first", [True, False])
@pytest.mark.parametrize("parent_flag", [None, False])
def test_one_role_without_a_named_filer_still_stops(couple_first, parent_flag):
    simulation = _simulation(couple_first, parent_flag)
    with pytest.raises(ValueError, match="some members"):
        simulation.calculate("md_529_deduction", YEAR)


@pytest.mark.parametrize("couple_first", [True, False])
def test_a_flag_on_every_filer_settles_both_returns(couple_first):
    # The couple's head gave $1,500 and the parent gave $2,500, the limit.
    deduction = _simulation(couple_first, parent_flag=True).calculate(
        "md_529_deduction", YEAR
    )
    expected = [1_500, 2_500] if couple_first else [2_500, 1_500]
    assert deduction.tolist() == expected
