"""Maryland's 529 subtraction stops when entered roles don't say who files.

A filer flag on one return stores false on a return without flags. If that
return also enters only some of its roles, nothing says who files it, so the
calculation stops. It also stops if a return enters everybody's role and names
two heads, or if its flags do. The YAML cases in
md_529_filer_partial_entries.yaml cover the amounts, but they can't expect an
error or choose what is calculated first.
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


COUPLE = (
    "JOINT",
    [
        {
            "age": 40,
            "is_tax_unit_head": True,
            "is_tax_unit_spouse": False,
            "tax_unit_role_input": "HEAD",
            "investment_in_529_plan_indv": 1_500,
        },
        {"age": 40, "is_tax_unit_head": False, "is_tax_unit_spouse": True},
    ],
)


def _family(parent_role, child_role, child_is_head):
    """A parent who gave $1,200 and a child of 12 who gave $100."""
    people = [
        {"age": 45, "is_tax_unit_head": True, "investment_in_529_plan_indv": 1_200},
        {
            "age": 12,
            "is_tax_unit_head": child_is_head,
            "investment_in_529_plan_indv": 100,
        },
    ]
    for person, role in zip(people, (parent_role, child_role)):
        person["is_tax_unit_spouse"] = False
        if role is not None:
            person["tax_unit_role_input"] = role
    return "HEAD_OF_HOUSEHOLD", people


def _returns(*returns):
    people, tax_units, households = {}, {}, {}
    for number, (status, members) in enumerate(returns):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            people[name] = {key: {YEAR: value} for key, value in member.items()}
        tax_units[f"return_{number}"] = {
            "members": names,
            "filing_status": {YEAR: status},
        }
        households[f"home_{number}"] = {"members": names, "state_code": {YEAR: "MD"}}
    return Simulation(
        situation={"people": people, "tax_units": tax_units, "households": households}
    )


@pytest.mark.parametrize("beside", ["alone", "couple first", "couple last"])
@pytest.mark.parametrize("child_role", ["HEAD", None])
def test_two_heads_on_one_return_still_stop(beside, child_role):
    family = _family("HEAD", child_role, child_is_head=True)
    returns = {
        "alone": [family],
        "couple first": [COUPLE, family],
        "couple last": [family, COUPLE],
    }[beside]
    simulation = _returns(*returns)
    with pytest.raises(ValueError, match="tax_unit_role_input"):
        simulation.calculate("md_529_deduction", YEAR)


def test_a_joint_return_still_needs_a_spouse_besides_the_head():
    head, spouse = COUPLE[1]
    people = [
        {**head, "is_tax_unit_spouse": True},
        {**spouse, "is_tax_unit_spouse": False},
    ]
    simulation = _returns(("JOINT", people))
    with pytest.raises(ValueError, match="some members"):
        simulation.calculate("md_529_deduction", YEAR)


def test_two_spouses_by_role_still_stop():
    head, spouse = COUPLE[1]
    people = [
        head,
        {**spouse, "tax_unit_role_input": "SPOUSE"},
        {**spouse, "is_tax_unit_spouse": False, "tax_unit_role_input": "SPOUSE"},
    ]
    simulation = _returns(("JOINT", people))
    with pytest.raises(ValueError, match="at most one SPOUSE"):
        simulation.calculate("md_529_deduction", YEAR)


@pytest.mark.parametrize("couple_first", [True, False])
def test_a_couples_missing_role_leaves_complete_roles_alone(couple_first):
    family = _family("HEAD", "DEPENDENT", child_is_head=False)
    returns = [COUPLE, family] if couple_first else [family, COUPLE]
    deduction = _returns(*returns).calculate("md_529_deduction", YEAR)
    # Tax-General 10-208(o)(2)(i): the child's own $100 stays out.
    expected = [1_500, 1_200] if couple_first else [1_200, 1_500]
    assert deduction.tolist() == expected


@pytest.mark.parametrize("first", [None, "is_tax_unit_dependent", "md_income_tax"])
def test_an_unrelated_adult_isnt_the_filer_in_any_order(first):
    # IRC 152(d)(1)(B): the adult of 48 with $3,000 can be a dependent in 2026,
    # and the student with $39,000 can't. The student gave $300.
    unrelated = {
        "age": 48,
        "employment_income": 3_000,
        "is_related_to_head_or_spouse": False,
        "investment_in_529_plan_indv": 5_000,
        "count_529_contribution_beneficiaries": 2,
    }
    student = {
        "age": 21,
        "employment_income": 39_000,
        "is_full_time_college_student": True,
        "investment_in_529_plan_indv": 300,
    }
    simulation = _returns(("SINGLE", [unrelated, student]))
    if first is not None:
        simulation.calculate(first, YEAR)
    assert simulation.calculate("md_529_deduction", YEAR).tolist() == [300]
