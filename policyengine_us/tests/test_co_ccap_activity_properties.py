"""Invariants of Colorado's child care activity requirement.

8 CCR 1403-1 section 3.111(B)(1) requires caretakers to take part in an eligible
activity, and (D) and (E) say which households qualify.

1. Work with annual inputs requires earnings at or above the federal minimum
   wage for any reported hours and weeks of one kind of work
   (3.111(G)(1)(b) and (G)(2)(d)).
   Reported college, secondary school and technical enrollment can qualify
   (3.111(G)(4)). Without the exempt paths,
   a household qualifies when a caretaker is in an activity and every other
   caretaker is in an activity or incapacitated (3.111(D)(1)(c), 3.111(E)).
2. No family without the requirement receives a subsidy: co_ccap_eligible and
   co_ccap_subsidy are both zero without it.
3. Raising a caretaker's earnings never removes the activity while hours stay
   the same. The income limit is a test of its own.
4. An adult who files separately, claims no eligible child, reports no child
   of their own, isn't named by the child's parent ids and isn't married to
   a named parent doesn't change the answer, whatever that adult earns.
5. When the child's parent ids name both parents, tax filing doesn't change the
   answer (3.111(D)(2)).
6. Child welfare and stabilization waivers and other approved monthly activities
   qualify a family (3.119(D), 3.121(B)(3)(a)). TANF receipt alone doesn't
   (3.111(D)(6), 3.115(C)).

The YAML cases pin single families. These generate earnings, hours, weeks and
family makeups, which YAML can't express.
"""

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation
from policyengine_us.variables.gov.states.co.ccap.co_ccap_child_activity_eligible import (
    meets_wage_floor,
)

YEAR = 2026
MONTH = "2026-01"
MINIMUM_WAGE = 7.25

caretakers = st.fixed_dictionaries(
    {
        "wages": st.integers(min_value=0, max_value=60_000),
        "business": st.integers(min_value=-30_000, max_value=60_000),
        "hours": st.integers(min_value=0, max_value=70),
        "weeks": st.integers(min_value=0, max_value=52),
        "student": st.booleans(),
        "part_time": st.booleans(),
        "secondary": st.booleans(),
        "technical": st.booleans(),
        "incapacitated": st.booleans(),
    }
)


def person_input(caretaker):
    return {
        "age": {YEAR: 30},
        "employment_income": {YEAR: caretaker["wages"]},
        "self_employment_income": {YEAR: caretaker["business"]},
        "weekly_hours_worked_before_lsr": {YEAR: caretaker["hours"]},
        "weeks_worked": {YEAR: caretaker["weeks"]},
        "is_full_time_college_student": {YEAR: caretaker["student"]},
        "is_part_time_college_student": {YEAR: caretaker.get("part_time", False)},
        "is_in_secondary_school": {YEAR: caretaker.get("secondary", False)},
        "technical_institution_student": {YEAR: caretaker.get("technical", False)},
        "co_ccap_incapacitated": {MONTH: caretaker["incapacitated"]},
        "co_ccap_other_activity": {MONTH: caretaker.get("other_activity", "NONE")},
    }


def simulate(
    caretakers,
    spm_unit=None,
    other_adult=None,
    child=None,
    link_parents=False,
    second_files_apart=False,
):
    names = [f"caretaker{index}" for index in range(len(caretakers))]
    people = {name: person_input(item) for name, item in zip(names, caretakers)}
    people["child"] = {"age": {YEAR: 3}, **(child or {})}
    family = names + ["child"]
    if link_parents:
        # Ids start at 1, since 0 means an unknown parent.
        for index, name in enumerate(family):
            people[name]["person_id"] = {YEAR: index + 1}
        for slot, index in zip(("parent_1_id", "parent_2_id"), range(len(names))):
            people["child"][slot] = {YEAR: index + 1}
    if second_files_apart and len(names) > 1:
        tax_units = {
            "claiming": {"members": [names[0], "child"]},
            "apart": {"members": names[1:]},
        }
    else:
        tax_units = {"claiming": {"members": family}}
    members = list(family)
    if other_adult is not None:
        people["other_adult"] = {"age": {YEAR: 60}, **other_adult}
        tax_units["other"] = {"members": ["other_adult"]}
        members.append("other_adult")
    situation = {
        "people": people,
        "tax_units": tax_units,
        "spm_units": {
            "spm_unit": {
                "members": members,
                "spm_unit_pre_subsidy_childcare_expenses": {YEAR: 12_000},
                **(spm_unit or {}),
            }
        },
        "families": {"family": {"members": members}},
        "marital_units": {name: {"members": [name]} for name in people},
        "households": {
            "household": {
                "members": members,
                "state_name": {YEAR: "CO"},
            }
        },
    }
    return Simulation(situation=situation)


def activity_eligible(simulation):
    # The child passes every other test, so the count turns on the caretakers.
    return bool(simulation.calculate("co_ccap_eligible_children", MONTH)[0])


def in_activity(caretaker):
    # Without weeks, or with a job and a business in one figure for weekly
    # hours, the inputs show no hourly rate, so positive earnings count.
    earnings = max(caretaker["wages"], 0) + max(caretaker["business"], 0)
    job_and_business = caretaker["wages"] > 0 and caretaker["business"] != 0
    weeks = 0 if job_and_business else caretaker["weeks"]
    floor = MINIMUM_WAGE * caretaker["hours"] * weeks
    studies = any(
        caretaker.get(flag, False)
        for flag in ("student", "part_time", "secondary", "technical")
    )
    works = earnings > 0 and earnings >= floor
    return studies or works


def rule_says_eligible(caretakers):
    active = [in_activity(item) for item in caretakers]
    covered = [
        is_active or item["incapacitated"]
        for is_active, item in zip(active, caretakers)
    ]
    return any(active) and all(covered)


@settings(max_examples=25, deadline=None)
@given(family=st.lists(caretakers, min_size=1, max_size=2))
# A dollar below and exactly at the floor for 2,080 hours.
@example(
    family=[
        {
            "wages": 15_079,
            "business": 0,
            "hours": 40,
            "weeks": 52,
            "student": False,
            "incapacitated": False,
        }
    ]
)
@example(
    family=[
        {
            "wages": 15_080,
            "business": 0,
            "hours": 40,
            "weeks": 52,
            "student": False,
            "incapacitated": False,
        }
    ]
)
# An incapacitated caretaker alone, and beside a working caretaker.
@example(
    family=[
        {
            "wages": 0,
            "business": 0,
            "hours": 0,
            "weeks": 0,
            "student": False,
            "incapacitated": True,
        }
    ]
)
@example(
    family=[
        {
            "wages": 20_000,
            "business": 0,
            "hours": 40,
            "weeks": 52,
            "student": False,
            "incapacitated": False,
        },
        {
            "wages": 0,
            "business": 0,
            "hours": 0,
            "weeks": 0,
            "student": False,
            "incapacitated": True,
        },
    ]
)
def test_activity_requirement_follows_the_rule(family):
    simulation = simulate(family)
    assert activity_eligible(simulation) == rule_says_eligible(family)


@settings(max_examples=15, deadline=None)
@given(family=st.lists(caretakers, min_size=1, max_size=2))
def test_no_family_without_the_requirement_receives_a_subsidy(family):
    simulation = simulate(family)
    eligible = bool(simulation.calculate("co_ccap_eligible", MONTH)[0])
    subsidy = float(simulation.calculate("co_ccap_subsidy", MONTH)[0])
    if not activity_eligible(simulation):
        assert not eligible
        assert subsidy == 0
    if eligible:
        assert activity_eligible(simulation)
    assert subsidy >= 0


@settings(max_examples=15, deadline=None)
@given(
    family=st.lists(caretakers, min_size=1, max_size=2),
    raise_by=st.integers(min_value=1, max_value=40_000),
)
def test_more_earnings_never_remove_the_activity(family, raise_by):
    before = activity_eligible(simulate(family))
    raised = [{**family[0], "wages": family[0]["wages"] + raise_by}] + family[1:]
    after = activity_eligible(simulate(raised))
    assert after >= before


@settings(max_examples=15, deadline=None)
@given(
    family=st.lists(caretakers, min_size=1, max_size=2),
    other_earnings=st.integers(min_value=0, max_value=60_000),
)
def test_an_unnamed_separate_filer_does_not_change_the_answer(family, other_earnings):
    alone = activity_eligible(simulate(family))
    beside = simulate(family, other_adult={"employment_income": {YEAR: other_earnings}})
    assert activity_eligible(beside) == alone


NO_ACTIVITY = {
    "wages": 0,
    "business": 0,
    "hours": 0,
    "weeks": 0,
    "student": False,
    "part_time": False,
    "incapacitated": False,
}
WORKING = {**NO_ACTIVITY, "wages": 30_000, "hours": 40, "weeks": 52}


@settings(max_examples=15, deadline=None)
@given(family=st.lists(caretakers, min_size=2, max_size=2))
# A working mother and a father at home who files separately.
@example(family=[WORKING, NO_ACTIVITY])
# An incapacitated mother and a working father who files separately.
@example(family=[{**NO_ACTIVITY, "incapacitated": True}, WORKING])
def test_parent_ids_make_tax_filing_irrelevant(family):
    together = activity_eligible(simulate(family, link_parents=True))
    apart = activity_eligible(
        simulate(family, link_parents=True, second_files_apart=True)
    )
    assert together == apart == rule_says_eligible(family)


def test_a_family_with_no_activity_fails_without_an_exempt_path():
    assert not activity_eligible(simulate([NO_ACTIVITY]))


@pytest.mark.parametrize(
    "path",
    [
        {"caretakers": [{**NO_ACTIVITY, "other_activity": "JOB_SEARCH"}]},
        {"caretakers": [{**NO_ACTIVITY, "other_activity": "COLORADO_WORKS"}]},
        {"spm_unit": {"co_ccap_homelessness_stabilization": {MONTH: True}}},
        {"child": {"co_ccap_child_welfare_activity_waiver": {MONTH: True}}},
    ],
)
def test_each_approved_path_qualifies_a_family(path):
    assert activity_eligible(simulate(**({"caretakers": [NO_ACTIVITY]} | path)))


def test_tanf_receipt_alone_is_not_an_exempt_path():
    # Under 3.111(D)(6) and 3.115(C), caretakers of children who receive basic
    # cash assistance must meet the low-income activity test.
    tanf = {"spm_unit": {"is_tanf_enrolled": {MONTH: True}}}
    assert not activity_eligible(simulate([NO_ACTIVITY], **tanf))


def test_the_wage_floor_is_exact_to_the_cent_for_every_thousandth_of_an_hour():
    # 744 hours is the longest month. Each thousandth of an hour is worth 0.725
    # cents, and half a cent rounds up.
    thousandths = np.arange(1, 744 * 1_000 + 1)
    floor_cents = (thousandths * 725 + 500) // 1_000
    hours = (thousandths / 1_000).astype(np.float32)
    at_floor = (floor_cents / 100).astype(np.float32)
    below = ((floor_cents - 1) / 100).astype(np.float32)
    assert meets_wage_floor(at_floor, hours, MINIMUM_WAGE).all()
    assert not meets_wage_floor(below, hours, MINIMUM_WAGE).any()


def test_direct_application_arrays_with_no_individual_entries():
    # Both families have authorized care and inactive parents. A direct
    # application triggers the activity test only for the applicant.
    homes = {"one": ["parent", "child"], "two": ["adult", "dependent"]}
    units = {name: {"members": members} for name, members in homes.items()}
    simulation = Simulation(
        situation={
            "people": {
                person: {"age": {2023: age}}
                for members in homes.values()
                for person, age in zip(members, (30, 4))
            },
            "spm_units": units,
            "tax_units": units,
            "families": units,
            "marital_units": {
                person: {"members": [person]}
                for members in homes.values()
                for person in members
            },
            "households": {
                name: {**unit, "state_name": {2023: "CO"}}
                for name, unit in units.items()
            },
        }
    )
    for month, entries in [("2023-08", [True, False]), ("2023-09", [False, True])]:
        simulation.set_input(
            "co_ccap_child_has_authorized_care", month, [False, True, False, True]
        )
        simulation.set_input("co_ccap_is_in_entry_process", month, entries)
        np.testing.assert_array_equal(
            simulation.calculate("co_ccap_eligible_children", month),
            np.logical_not(entries),
        )
