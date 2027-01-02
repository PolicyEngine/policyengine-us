"""Check Vermont CCFAP attendance across bills, family shares and rate schedules.

Once a child under 13 has care hours, adding a sibling with no schedule and no
bill of their own leaves the payment, family expense and counted subsidy
unchanged for the same pooled bill and family share. A sibling's own positive
charge counts the same as an hour of care. When the family enters one bill, so
does care entered by days or, for a sibling under 18, as a separate after-school
bill. Of the schedule inputs a family types for a sibling, one positive input is
enough to count, and zero and negative inputs never do. When each child's care
is entered in weekly hours, care hours on an adult parent the program doesn't
cover leave all three amounts unchanged, including when the model uses bills as
a proxy. From 2024 on, so do care hours on such a parent under 18, with or
without tax unit roles. Each family's payment is the same alone and beside a
family that reports charges differently, when both enter care hours and tax unit
roles the same way. While charges cap the state rate, a sibling in reported free
care adds nothing to the payment.
"""

from itertools import combinations, product

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

WEEKS = 52
TOLERANCE = 0.02
PROVIDERS = ["LICENSED_CENTER", "REGISTERED_HOME"]
# 2023 caps the state rate at the bill through December 16; 2024 and 2026 pay it.
YEARS = [2023, 2024, 2026]


def vermont(
    children,
    weekly_bill,
    weekly_share,
    year=2026,
    parent_hours=0,
    parent_age=30,
    roles=True,
):
    """Weekly state payment, family expense and counted subsidy."""
    members = ["parent", *children]
    parent = {"age": {year: parent_age}}
    if parent_hours:
        parent["childcare_hours_per_week"] = {year: parent_hours}
    people = {"parent": parent}
    for name, child in children.items():
        person = {
            "age": {year: child["age"]},
            "vt_ccfap_provider_type": {year: child["provider"]},
        }
        if roles:
            person["is_tax_unit_dependent"] = {year: True}
        if child["hours"]:
            person["childcare_hours_per_week"] = {year: child["hours"]}
        if "charge" in child:
            person["pre_subsidy_childcare_expenses"] = {year: child["charge"]}
        for name_of_input, value in child.get("other_inputs", {}).items():
            person[name_of_input] = {year: value}
        people[name] = person
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {
            "spm_unit": {
                "members": members,
                "vt_ccfap_eligible": {year: True},
                "vt_ccfap_family_share": {year: weekly_share * WEEKS},
                "spm_unit_pre_subsidy_childcare_expenses": {year: weekly_bill * WEEKS},
            }
        },
        "families": {"family": {"members": members}},
        "marital_units": {"marital_unit": {"members": ["parent"]}},
        "households": {"household": {"members": members, "state_name": {year: "VT"}}},
    }
    simulation = Simulation(situation=situation)
    return [
        float(simulation.calculate(name, year)[0]) / WEEKS
        for name in (
            "child_care_subsidies",
            "childcare_expenses",
            "household_child_care_subsidies",
        )
    ]


@settings(max_examples=15, deadline=None)
# Part-time, full-time and extended care for the child with hours; a sibling who
# is an infant, a preschooler or school age; no bill and no share.
@example(
    hours=10,
    age=3,
    sibling_age=10,
    provider=0,
    sibling_provider=0,
    bill=350,
    share=300,
    year=2026,
)
@example(
    hours=35,
    age=3,
    sibling_age=0,
    provider=0,
    sibling_provider=1,
    bill=350,
    share=0,
    year=2026,
)
@example(
    hours=60,
    age=1,
    sibling_age=4,
    provider=1,
    sibling_provider=0,
    bill=0,
    share=50,
    year=2026,
)
# Until December 17, 2023 the bill caps the rate, and half of $350 falls below the $325
# full-time preschool rate.
@example(
    hours=35,
    age=3,
    sibling_age=0,
    provider=0,
    sibling_provider=1,
    bill=350,
    share=0,
    year=2023,
)
# One hour at age 12 and 70 hours at age 0.
@example(
    hours=1,
    age=12,
    sibling_age=0,
    provider=0,
    sibling_provider=1,
    bill=350,
    share=0,
    year=2026,
)
@example(
    hours=70,
    age=0,
    sibling_age=12,
    provider=1,
    sibling_provider=0,
    bill=350,
    share=0,
    year=2026,
)
# Each side of the part-time to full-time edge (25 hours) and the full-time to
# extended edge (50 hours).
@example(
    hours=25,
    age=4,
    sibling_age=7,
    provider=0,
    sibling_provider=0,
    bill=300,
    share=0,
    year=2023,
)
@example(
    hours=26,
    age=4,
    sibling_age=7,
    provider=1,
    sibling_provider=1,
    bill=300,
    share=100,
    year=2024,
)
@example(
    hours=50,
    age=2,
    sibling_age=9,
    provider=0,
    sibling_provider=1,
    bill=800,
    share=0,
    year=2026,
)
@example(
    hours=51,
    age=2,
    sibling_age=9,
    provider=1,
    sibling_provider=0,
    bill=800,
    share=200,
    year=2023,
)
# The weekly family share equals the full-time preschool rate.
@example(
    hours=35,
    age=3,
    sibling_age=12,
    provider=0,
    sibling_provider=0,
    bill=350,
    share=439,
    year=2026,
)
@given(
    hours=st.integers(min_value=1, max_value=70),
    age=st.integers(min_value=0, max_value=12),
    sibling_age=st.integers(min_value=0, max_value=18),
    provider=st.integers(min_value=0, max_value=1),
    sibling_provider=st.integers(min_value=0, max_value=1),
    bill=st.integers(min_value=0, max_value=800),
    share=st.integers(min_value=0, max_value=600),
    year=st.sampled_from(YEARS),
)
def test_a_sibling_with_no_hours_adds_nothing(
    hours, age, sibling_age, provider, sibling_provider, bill, share, year
):
    child = {"age": age, "hours": hours, "provider": PROVIDERS[provider]}
    sibling = {"age": sibling_age, "hours": 0, "provider": PROVIDERS[sibling_provider]}
    alone = vermont({"child": child}, bill, share, year)
    with_sibling = vermont({"child": child, "sibling": sibling}, bill, share, year)
    assert with_sibling == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=10, deadline=None)
# Hours on the parent alone, on a 17-year-old parent alone with and without
# tax unit roles, and on the parent beside a child with hours before 2024.
@example(
    parent_hours=10,
    parent_age=30,
    roles=True,
    hours=0,
    sibling_hours=0,
    bill=350,
    share=0,
    year=2026,
)
@example(
    parent_hours=10,
    parent_age=17,
    roles=True,
    hours=0,
    sibling_hours=0,
    bill=350,
    share=0,
    year=2026,
)
@example(
    parent_hours=10,
    parent_age=17,
    roles=False,
    hours=0,
    sibling_hours=0,
    bill=350,
    share=0,
    year=2026,
)
@example(
    parent_hours=40,
    parent_age=18,
    roles=False,
    hours=35,
    sibling_hours=0,
    bill=350,
    share=0,
    year=2023,
)
@given(
    parent_hours=st.integers(min_value=1, max_value=70),
    parent_age=st.integers(min_value=14, max_value=60),
    roles=st.booleans(),
    hours=st.integers(min_value=0, max_value=70),
    sibling_hours=st.integers(min_value=0, max_value=70),
    bill=st.integers(min_value=0, max_value=800),
    share=st.integers(min_value=0, max_value=600),
    year=st.sampled_from(YEARS),
)
def test_a_parents_care_hours_change_nothing(
    parent_hours, parent_age, roles, hours, sibling_hours, bill, share, year
):
    # Until December 17, 2023 every minor with hours takes a share of the capped bill.
    if year == 2023:
        parent_age = max(parent_age, 18)
    children = {
        "toddler": {"age": 1, "hours": hours, "provider": "LICENSED_CENTER"},
        "sibling": {"age": 0, "hours": sibling_hours, "provider": "REGISTERED_HOME"},
    }
    without = vermont(children, bill, share, year, 0, parent_age, roles)
    with_parent_hours = vermont(
        children, bill, share, year, parent_hours, parent_age, roles
    )
    assert with_parent_hours == pytest.approx(without, abs=TOLERANCE)


@settings(max_examples=6, deadline=None)
@example(hours=35, charge=400, sibling_charge=96, share=0, year=2026)
@example(hours=35, charge=400, sibling_charge=96, share=50, year=2023)
@given(
    hours=st.integers(min_value=1, max_value=70),
    charge=st.integers(min_value=1, max_value=800),
    sibling_charge=st.integers(min_value=1, max_value=800),
    share=st.integers(min_value=0, max_value=600),
    year=st.sampled_from(YEARS),
)
def test_a_siblings_own_charge_counts_as_care(
    hours, charge, sibling_charge, share, year
):
    def family(sibling_hours):
        children = {
            "preschooler": {
                "age": 3,
                "hours": hours,
                "provider": "LICENSED_CENTER",
                "charge": charge * WEEKS,
            },
            "sibling": {
                "age": 10,
                "hours": sibling_hours,
                "provider": "LICENSED_CENTER",
                "charge": sibling_charge * WEEKS,
            },
        }
        return vermont(children, charge + sibling_charge, share, year)

    # One hour and no hours both draw the part-time rate.
    assert family(0) == pytest.approx(family(1), abs=TOLERANCE)


@settings(max_examples=5, deadline=None)
@example(entry=("childcare_hours_per_day", 3), hours=35, age=10, share=0, year=2026)
@example(entry=("childcare_days_per_week", 5), hours=35, age=10, share=0, year=2026)
@example(
    entry=("childcare_attending_days_per_month", 21),
    hours=60,
    age=0,
    share=50,
    year=2024,
)
@example(entry=("after_school_expenses", 5_000), hours=10, age=7, share=0, year=2026)
@example(entry=("after_school_expenses", 5_000), hours=35, age=10, share=0, year=2023)
@given(
    entry=st.one_of(
        st.tuples(st.just("childcare_hours_per_day"), st.integers(1, 12)),
        st.tuples(st.just("childcare_days_per_week"), st.integers(1, 7)),
        st.tuples(st.just("childcare_attending_days_per_month"), st.integers(1, 23)),
        st.tuples(st.just("after_school_expenses"), st.integers(1, 20_000)),
    ),
    hours=st.integers(min_value=1, max_value=70),
    age=st.integers(min_value=0, max_value=12),
    share=st.integers(min_value=0, max_value=600),
    year=st.sampled_from(YEARS),
)
def test_care_entered_another_way_counts_as_care(entry, hours, age, share, year):
    def payment(sibling_hours, other_inputs):
        children = {
            "preschooler": {"age": 3, "hours": hours, "provider": "LICENSED_CENTER"},
            "sibling": {
                "age": age,
                "hours": sibling_hours,
                "provider": "LICENSED_CENTER",
                "other_inputs": other_inputs,
            },
        }
        return vermont(children, 350, share, year)[0]

    # One hour and no weekly hours both draw the part-time rate.
    assert payment(0, dict([entry])) == pytest.approx(payment(1, {}), abs=TOLERANCE)


SCHEDULE_INPUTS = [
    "childcare_hours_per_week",
    "childcare_hours_per_day",
    "childcare_days_per_week",
    "childcare_attending_days_per_month",
]


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_a_sibling_counts_when_a_typed_schedule_is_positive(count):
    # Every sign of every set of inputs, one simulation for each set, because
    # Core fills an input for everyone once a household types it for anyone.
    for typed in combinations(SCHEDULE_INPUTS, count):
        signs = list(product([-1, 0, 1], repeat=count))
        people, spm_units, households = {}, {}, {}
        for i, values in enumerate(signs):
            members = [f"parent_{i}", f"preschooler_{i}", f"sibling_{i}"]
            schedules = [{}, {typed[0]: 1}, dict(zip(typed, values))]
            for name, age, schedule in zip(members, [30, 3, 10], schedules):
                people[name] = {
                    "age": {2026: age},
                    "is_tax_unit_dependent": {2026: age < 18},
                    "vt_ccfap_provider_type": {"2026-01": "LICENSED_CENTER"},
                    **{key: {2026: value} for key, value in schedule.items()},
                }
            spm_units[f"unit_{i}"] = {
                "members": members,
                "vt_ccfap_eligible": {"2026-01": True},
                "vt_ccfap_family_share": {"2026-01": 0},
                "spm_unit_pre_subsidy_childcare_expenses": {2026: 18_200},
            }
            households[f"home_{i}"] = {"members": members, "state_code": {2026: "VT"}}
        situation = {"people": people, "spm_units": spm_units, "households": households}
        payments = Simulation(situation=situation).calculate("vt_ccfap", "2026-01")
        # Part-time center rates: $240 for the preschooler, $204 for the sibling.
        expected = [
            (240 + 204 * any(value > 0 for value in values)) * WEEKS / 12
            for values in signs
        ]
        assert payments == pytest.approx(expected, abs=TOLERANCE), typed


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("age", [13, 18])
def test_an_eligible_teenager_with_no_care_adds_nothing(age, year):
    child = {"age": 3, "hours": 35, "provider": "LICENSED_CENTER"}
    teenager = {
        "age": age,
        "hours": 0,
        "provider": "LICENSED_CENTER",
        "other_inputs": {"is_under_court_supervision": True},
    }
    alone = vermont({"child": child}, 350, 0, year)
    with_teenager = vermont({"child": child, "teenager": teenager}, 350, 0, year)
    assert with_teenager == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=5, deadline=None)
# A $400 weekly bill above the $325 preschool rate, split evenly, would cap each
# child at $200.
@example(hours=35, sibling_hours=20, bill=400)
@example(hours=35, sibling_hours=0, bill=100)
@given(
    hours=st.integers(min_value=1, max_value=70),
    sibling_hours=st.integers(min_value=0, max_value=70),
    bill=st.integers(min_value=0, max_value=800),
)
def test_free_care_adds_nothing_while_charges_cap_the_rate(hours, sibling_hours, bill):
    child = {"age": 3, "hours": hours, "provider": "LICENSED_CENTER"}
    sibling = {
        "age": 10,
        "hours": sibling_hours,
        "provider": "LICENSED_CENTER",
        "charge": 0,
    }
    # Charges cap the rate in every month of 2022.
    alone = vermont({"child": child}, bill, 0, 2022)
    with_sibling = vermont({"child": child, "sibling": sibling}, bill, 0, 2022)
    assert with_sibling[0] == pytest.approx(alone[0], abs=TOLERANCE)


def monthly_payments(period, weekly_bill, **family_hours):
    """One preschooler and a sibling without hours in each SPM unit."""
    year = int(period[:4])
    people = {}
    spm_units = {}
    households = {}
    for family, hours in family_hours.items():
        parent = f"{family}_parent"
        child = f"{family}_preschooler"
        sibling = f"{family}_sibling"
        members = [parent, child, sibling]
        people[parent] = {"age": {year: 30}}
        for name, age in ((child, 3), (sibling, 10)):
            people[name] = {
                "age": {year: age},
                "is_tax_unit_dependent": {year: True},
                "immigration_status": {year: "CITIZEN"},
                "vt_ccfap_provider_type": {period: "LICENSED_CENTER"},
            }
        if hours:
            people[child]["childcare_hours_per_week"] = {year: hours}
        if family == "itemized":
            people[child]["pre_subsidy_childcare_expenses"] = {
                year: weekly_bill * WEEKS
            }
        spm_units[family] = {
            "members": members,
            "vt_ccfap_eligible": {period: True},
            "vt_ccfap_family_share": {period: 0},
            "spm_unit_pre_subsidy_childcare_expenses": {year: weekly_bill * WEEKS},
        }
        households[family] = {"members": members, "state_code": {year: "VT"}}
    situation = {"people": people, "spm_units": spm_units, "households": households}
    return Simulation(situation=situation).calculate("vt_ccfap", period)


@settings(max_examples=4, deadline=None)
@example(period="2023-12", pooled_hours=35, itemized_hours=0, bill=100)
@example(period="2023-12", pooled_hours=0, itemized_hours=35, bill=350)
@example(period="2026-01", pooled_hours=0, itemized_hours=35, bill=350)
@example(period="2026-01", pooled_hours=35, itemized_hours=0, bill=100)
@given(
    period=st.sampled_from(["2023-12", "2026-01"]),
    pooled_hours=st.integers(min_value=0, max_value=70),
    itemized_hours=st.integers(min_value=0, max_value=70),
    bill=st.integers(min_value=1, max_value=800),
)
def test_another_familys_charges_leave_payment_unchanged(
    period, pooled_hours, itemized_hours, bill
):
    pooled = monthly_payments(period, bill, pooled=pooled_hours)
    itemized = monthly_payments(period, bill, itemized=itemized_hours)
    together = monthly_payments(
        period, bill, pooled=pooled_hours, itemized=itemized_hours
    )
    assert together == pytest.approx([pooled[0], itemized[0]], abs=TOLERANCE)
