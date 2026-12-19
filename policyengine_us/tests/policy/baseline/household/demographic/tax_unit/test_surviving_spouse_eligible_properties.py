"""Exhaustive property checks for surviving spouse filing status.

The grid checks that confirmed children qualify independently of income, known
other relationships never qualify, and unknown relationships keep the ordinary
dependency test. All combinations share one vectorized simulation.
"""

import itertools

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.system import system

PERIOD = 2025
EXEMPTION_AMOUNT = system.parameters(PERIOD).gov.irs.income.exemption.amount

SURVIVING_SPOUSE = [True, False]
MARRIED = [False, True]
# Under 19 (qualifying child by age), an adult child, an elderly relative.
AGES = [10, 31, 88]
INCOMES = [0, 3_000, EXEMPTION_AMOUNT - 1, EXEMPTION_AMOUNT, 12_000, 50_000]
DISABLED = [False, True]
# Expected relationship classification for each input scenario. The "other"
# person is a relative who lives in the household and files separately.
RELATIONSHIPS = {
    "unmarked": "UNKNOWN",
    "parent": "OTHER",
    "grandparent": "OTHER",
    "unrelated": "OTHER",
    "names_head": "CHILD",
    "names_absent_parent_only": "UNKNOWN",
    # The supplied relationship identifies a stepchild with two other parent IDs.
    "explicit_stepchild": "CHILD",
    "names_other": "UNKNOWN",
    "head_has_ids": "UNKNOWN",
    "named_as_head_parent": "OTHER",
    "shares_parent_with_head": "OTHER",
    "parent_names_head": "OTHER",
    "parent_shares_parent_with_head": "OTHER",
}
NEEDS_OTHER = {"names_other", "parent_names_head", "parent_shares_parent_with_head"}

UNITS = [
    dict(
        surviving=surviving,
        married=married,
        age=age,
        income=income,
        disabled=disabled,
        relationship=relationship,
    )
    for surviving, married, age, income, disabled, relationship in itertools.product(
        SURVIVING_SPOUSE, MARRIED, AGES, INCOMES, DISABLED, RELATIONSHIPS
    )
] + [
    dict(surviving=surviving, married=married, relationship=None)
    for surviving in SURVIVING_SPOUSE
    for married in MARRIED
]
# Ids that name no one in the simulation.
ABSENT_ID = 10_000_000


def _situation():
    year = str(PERIOD)
    people, tax_units, marital_units, households = {}, {}, {}, {}
    for i, unit in enumerate(UNITS):
        head, spouse, dependent, other = (f"{r}_{i}" for r in ("h", "s", "d", "o"))
        head_id, spouse_id, dependent_id, other_id = (4 * i + k for k in (1, 2, 3, 4))
        absent_id, second_absent_id = ABSENT_ID + 2 * i, ABSENT_ID + 2 * i + 1
        members = [head]
        people[head] = {
            "person_id": {year: head_id},
            "age": {year: 58},
            "is_tax_unit_head": {year: True},
            "is_tax_unit_spouse": {year: False},
            "is_surviving_spouse": {year: unit["surviving"]},
        }
        if unit["married"]:
            members.append(spouse)
            people[spouse] = {
                "person_id": {year: spouse_id},
                "age": {year: 65},
                "is_tax_unit_head": {year: False},
                "is_tax_unit_spouse": {year: True},
            }
        marital_units[f"m_{i}"] = {"members": members[:]}
        tax_units[f"t_{i}"] = {"members": members}
        households[f"g_{i}"] = {"members": members[:]}
        relationship = unit["relationship"]
        if relationship is None:
            continue
        members.append(dependent)
        households[f"g_{i}"]["members"].append(dependent)
        parent_ids = {
            "names_head": (head_id, 0),
            "names_absent_parent_only": (absent_id, 0),
            "explicit_stepchild": (absent_id, second_absent_id),
            "shares_parent_with_head": (absent_id, 0),
        }.get(relationship, (other_id, 0) if relationship in NEEDS_OTHER else (0, 0))
        people[dependent] = {
            "person_id": {year: dependent_id},
            "parent_1_id": {year: parent_ids[0]},
            "parent_2_id": {year: parent_ids[1]},
            "age": {year: unit["age"]},
            "is_tax_unit_head": {year: False},
            "is_tax_unit_spouse": {year: False},
            "is_tax_unit_dependent": {year: True},
            "employment_income": {year: unit["income"]},
            "is_permanently_and_totally_disabled": {year: unit["disabled"]},
            "is_parent_of_filer_or_spouse": {year: relationship == "parent"},
            "is_grandparent_of_filer_or_spouse": {year: relationship == "grandparent"},
            "is_related_to_head_or_spouse": {year: relationship != "unrelated"},
        }
        if relationship == "explicit_stepchild":
            people[dependent]["surviving_spouse_dependent_relationship"] = {
                year: "CHILD"
            }
        marital_units[f"dm_{i}"] = {"members": [dependent]}
        head_parent_id = {
            "head_has_ids": absent_id,
            "named_as_head_parent": dependent_id,
            "shares_parent_with_head": absent_id,
            "parent_shares_parent_with_head": absent_id,
        }.get(relationship)
        if head_parent_id is not None:
            people[head]["parent_1_id"] = {year: head_parent_id}
        if relationship in NEEDS_OTHER:
            other_parent_id = {
                "parent_names_head": head_id,
                "parent_shares_parent_with_head": absent_id,
            }.get(relationship, 0)
            people[other] = {
                "person_id": {year: other_id},
                "parent_1_id": {year: other_parent_id},
                "age": {year: 40},
                "is_tax_unit_head": {year: True},
                "is_tax_unit_spouse": {year: False},
            }
            marital_units[f"om_{i}"] = {"members": [other]}
            tax_units[f"ot_{i}"] = {"members": [other]}
            households[f"g_{i}"]["members"].append(other)

    def copy(groups):
        return {name: {"members": g["members"][:]} for name, g in groups.items()}

    return {
        "people": people,
        "tax_units": tax_units,
        "marital_units": marital_units,
        "spm_units": copy(households),
        "families": copy(households),
        "households": households,
    }


def _field(name, default):
    return np.array([unit.get(name, default) for unit in UNITS])


@pytest.fixture(scope="module")
def grid():
    sim = Simulation(situation=_situation())
    position = {name: i for i, name in enumerate(sim.populations["tax_unit"].ids)}
    order = [position[f"t_{i}"] for i in range(len(UNITS))]

    def calc(variable):
        return np.asarray(sim.calculate(variable, PERIOD))[order]

    relationship = np.array([RELATIONSHIPS.get(u["relationship"], "") for u in UNITS])
    return {
        "eligible": calc("surviving_spouse_eligible"),
        "hoh": calc("head_of_household_eligible"),
        "filing_status": sim.calculate("filing_status", PERIOD).decode_to_str()[order],
        "child_dependents": calc("tax_unit_child_dependents"),
        "surviving": _field("surviving", False),
        "married": _field("married", False),
        "has_dependent": np.array([u["relationship"] is not None for u in UNITS]),
        "is_child": relationship == "CHILD",
        "unknown_relationship": relationship == "UNKNOWN",
        "is_other": relationship == "OTHER",
        "age": _field("age", -1),
        "income": _field("income", -1),
        "disabled": _field("disabled", False),
    }


def test_matches_reference_rule(grid):
    dependent_qualifies = grid["is_child"] | (
        grid["unknown_relationship"] & (grid["child_dependents"] > 0)
    )
    expected = grid["surviving"] & ~grid["married"] & dependent_qualifies
    assert len(grid["eligible"]) == len(UNITS)
    np.testing.assert_array_equal(grid["eligible"], expected)


def test_confirmed_child_income_never_changes_eligibility(grid):
    groups = {}
    for i, unit in enumerate(UNITS):
        if grid["is_child"][i]:
            key = tuple(value for name, value in unit.items() if name != "income")
            groups.setdefault(key, set()).add(bool(grid["eligible"][i]))
    assert len(groups) * len(INCOMES) == grid["is_child"].sum()
    assert all(len(values) == 1 for values in groups.values())


def test_non_child_dependents_never_qualify(grid):
    is_other = grid["is_other"]
    assert is_other.any()
    assert not grid["eligible"][is_other].any()


def test_eligibility_requires_unmarried_surviving_spouse_with_dependent(grid):
    eligible = grid["eligible"]
    assert eligible.any()
    assert (~grid["has_dependent"]).sum() == len(SURVIVING_SPOUSE) * len(MARRIED)
    assert grid["surviving"][eligible].all()
    assert not grid["married"][eligible].any()
    assert grid["has_dependent"][eligible].all()


def test_filing_status_follows_eligibility(grid):
    eligible = grid["eligible"]
    np.testing.assert_array_equal(grid["filing_status"] == "SURVIVING_SPOUSE", eligible)
    assert not (eligible & grid["hoh"]).any()


def test_only_change_for_children_is_dropping_income_test(grid):
    # Differential against the previous rule, which counted child dependents
    # under is_child_dependent and so applied the gross income test.
    previous = grid["surviving"] & ~grid["married"] & (grid["child_dependents"] > 0)
    is_child = grid["is_child"]
    unknown = grid["unknown_relationship"]
    assert unknown.any()
    np.testing.assert_array_equal(grid["eligible"][unknown], previous[unknown])
    # Every confirmed child unit the previous rule accepted stays eligible.
    assert grid["eligible"][previous & is_child].all()
    # Units added are adult, non-disabled children whose income fails the
    # qualifying relative gross income test.
    added = grid["eligible"] & ~previous
    assert added.any()
    assert is_child[added].all()
    assert (grid["age"][added] >= 19).all()
    assert not grid["disabled"][added].any()
    assert (grid["income"][added] >= EXEMPTION_AMOUNT).all()
