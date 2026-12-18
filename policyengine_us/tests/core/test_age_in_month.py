"""A monthly age given for one person leaves everyone else at their yearly age."""

import re
from pathlib import Path

import pytest

import policyengine_us
from policyengine_us import Simulation
from policyengine_us.tools.social_security_inputs import (
    export_source_inputs,
    reload_source_inputs,
)

MONTH = "2026-10"


def simulate(people, axes=None, state="MD"):
    members = list(people)
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {"spm_unit": {"members": members}},
        "families": {"family": {"members": members}},
        "households": {
            "household": {"members": members, "state_code": {"2026": state}}
        },
    }
    if axes:
        situation["axes"] = axes
    return Simulation(situation=situation)


def test_an_adult_without_a_monthly_age_is_not_a_newborn():
    simulation = simulate(
        {
            "older": {"age": {"2026": 60}},
            "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        }
    )
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]
    # Nobody is a child, so neither adult is exempt from the SNAP time limit
    # for living with one.
    child_present = simulation.calculate("has_snap_abawd_household_child", MONTH)
    assert child_present.tolist() == [False, False]


@pytest.mark.parametrize(
    "older, younger, month, expected",
    [
        ({"age": {"2026": 60}}, {"age": {"2026": 30}}, MONTH, [60, 30]),
        # Other months use the yearly ages.
        (
            {"age": {"2026": 60}},
            {"age": {"2026": 30}, "monthly_age": {MONTH: 29}},
            "2026-09",
            [60, 30],
        ),
        # Each person keeps the months they enter.
        (
            {"age": {"2026": 60}, "monthly_age": {"2026-09": 59}},
            {"age": {"2026": 30}, "monthly_age": {MONTH: 29}},
            MONTH,
            [60, 29],
        ),
        # An age can be an arithmetic expression, and a month can drop its 0.
        (
            {"age": {"2026": "59 + 1"}},
            {"age": {"2026": 30}, "monthly_age": {"2026-1": 29}},
            "2026-01",
            [60, 29],
        ),
    ],
    ids=["no monthly ages", "another month", "different months", "expression"],
)
def test_the_age_used(older, younger, month, expected):
    simulation = simulate({"older": older, "younger": younger})
    assert simulation.calculate("age_in_month", month).tolist() == expected


def test_a_newborns_monthly_age_of_zero_stays():
    simulation = simulate({"parent": {}, "newborn": {"monthly_age": {MONTH: 0}}})
    # Neither gives a yearly age, so both have the model's default of 40.
    assert simulation.calculate("age", 2026).tolist() == [40, 40]
    assert simulation.calculate("age_in_month", MONTH).tolist() == [40, 0]


def test_a_swept_yearly_age():
    axis = {"name": "age", "period": "2026", "min": 20, "max": 60, "count": 3}
    simulation = simulate(
        {"swept": {}, "other": {"monthly_age": {MONTH: 30}}}, [[axis]]
    )
    ages = simulation.calculate("age_in_month", MONTH).tolist()
    assert ages == [20, 30, 40, 30, 60, 30]


def test_a_swept_monthly_age():
    axis = {"name": "monthly_age", "period": MONTH, "min": 0, "max": 2, "count": 3}
    people = {"swept": {"age": {"2026": 1}}, "other": {"age": {"2026": 35}}}
    ages = simulate(people, [[axis]]).calculate("age_in_month", MONTH).tolist()
    assert ages == [0, 35, 1, 35, 2, 35]


def test_changing_an_age_later():
    simulation = simulate(
        {
            "older": {"age": {"2026": 60}},
            "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        }
    )
    assert simulation.calculate("age_in_month", MONTH).tolist() == [60, 30]
    simulation.get_holder("age").set_input("2026", [61, 31])
    # The younger person's monthly age was entered, so it stays.
    assert simulation.calculate("age_in_month", MONTH).tolist() == [61, 30]
    simulation.get_holder("monthly_age").set_input(MONTH, [62, 32])
    assert simulation.calculate("age_in_month", MONTH).tolist() == [62, 32]


def test_saved_inputs_keep_who_entered_an_age():
    people = {
        "older": {"age": {"2026": 60}},
        "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        "newborn": {"age": {"2026": 1}, "monthly_age": {MONTH: 0}},
    }
    reloaded = reload_source_inputs(export_source_inputs(simulate(people)))
    assert reloaded.calculate("age_in_month", MONTH).tolist() == [60, 30, 0]


@pytest.mark.parametrize("infant_first", [True, False])
@pytest.mark.parametrize(
    "monthly, total",
    [({}, 12 * 30), ({"monthly_age": {"2026-01": 29}}, 29 + 11 * 30)],
    ids=["no monthly age", "a month"],
)
def test_one_persons_entry_for_the_whole_year(infant_first, monthly, total):
    # Massachusetts reads the months in an infant's year from this sum.
    people = {
        "infant": {"monthly_age": {"2026": 5}},
        "parent": {"age": {"2026": 30}, **monthly},
    }
    if not infant_first:
        people = dict(reversed(people.items()))
    ages = simulate(people).calculate("age_in_month", 2026).tolist()
    expected = [5, total]
    assert ages == pytest.approx(expected if infant_first else expected[::-1])


def test_georgia_tanf_does_not_count_an_adult_without_a_monthly_age_as_a_child():
    simulation = simulate(
        {
            "older": {"age": {"2026": 60}},
            "younger": {"age": {"2026": 30}, "monthly_age": {MONTH: 30}},
        },
        state="GA",
    )
    eligible = simulation.calculate("ga_tanf_child_age_eligible", MONTH)
    assert eligible.tolist() == [False, False]


# Files that read monthly_age itself, with the number of reads. Each handles
# the zero that people without a monthly age read there.
DIRECT_MONTHLY_AGE_READS = {
    "household/demographic/age/age_in_month.py": 1,
    "gov/hhs/medicaid/eligibility/long_term_care/financial/"
    "medicaid_ltss_financial_pathway.py": 6,
}


def test_rules_read_age_in_month():
    # Once anyone has a monthly_age for a month, everyone without one reads 0
    # there, so a rule that reads monthly_age treats adults as newborns.
    root = Path(policyengine_us.__file__).parent / "variables"
    reads = {}
    for path in sorted(root.rglob("*.py")):
        count = len(re.findall(r"\(\s*[\"']monthly_age[\"']", path.read_text()))
        if count:
            reads[path.relative_to(root).as_posix()] = count
    assert reads == DIRECT_MONTHLY_AGE_READS
