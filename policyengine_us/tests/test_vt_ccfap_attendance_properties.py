"""Check Vermont CCFAP attendance across bills, family shares and rate schedules.

Once a child has care hours, adding a sibling with zero hours leaves the
payment, family expense and counted subsidy unchanged for the same pooled
bill. Care hours on a parent outside Vermont's child eligibility rules leave
all three amounts unchanged, including when the model uses bills as a proxy.
Each family's payment is the same alone and beside a family that reports
charges differently. While charges cap the state rate, a sibling in reported
free care adds nothing to the payment.
"""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

WEEKS = 52
TOLERANCE = 0.02
PROVIDERS = ["LICENSED_CENTER", "REGISTERED_HOME"]
# 2023 caps the state rate at the bill; 2024 and 2026 pay the state rate.
YEARS = [2023, 2024, 2026]


def vermont(children, weekly_bill, weekly_share, year=2026, adult_hours=0):
    """Weekly state payment, family expense and counted subsidy."""
    members = ["parent", *children]
    parent = {"age": {year: 30}}
    if adult_hours:
        parent["childcare_hours_per_week"] = {year: adult_hours}
    people = {"parent": parent}
    for name, child in children.items():
        person = {
            "age": {year: child["age"]},
            "is_tax_unit_dependent": {year: True},
            "vt_ccfap_provider_type": {year: child["provider"]},
        }
        if child["hours"]:
            person["childcare_hours_per_week"] = {year: child["hours"]}
        if "charge" in child:
            person["pre_subsidy_childcare_expenses"] = {year: child["charge"]}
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
# Through 2023 the bill caps the rate, and half of $350 falls below the $325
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
    sibling_age=st.integers(min_value=0, max_value=12),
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
# Hours on the parent alone, and on the parent beside a child with hours before
# 2024.
@example(adult_hours=10, hours=0, sibling_hours=0, bill=350, share=0, year=2026)
@example(adult_hours=40, hours=35, sibling_hours=0, bill=350, share=0, year=2023)
@given(
    adult_hours=st.integers(min_value=1, max_value=70),
    hours=st.integers(min_value=0, max_value=70),
    sibling_hours=st.integers(min_value=0, max_value=70),
    bill=st.integers(min_value=0, max_value=800),
    share=st.integers(min_value=0, max_value=600),
    year=st.sampled_from(YEARS),
)
def test_a_parents_care_hours_change_nothing(
    adult_hours, hours, sibling_hours, bill, share, year
):
    children = {
        "preschooler": {"age": 3, "hours": hours, "provider": "LICENSED_CENTER"},
        "sibling": {"age": 10, "hours": sibling_hours, "provider": "REGISTERED_HOME"},
    }
    without = vermont(children, bill, share, year)
    with_adult_hours = vermont(children, bill, share, year, adult_hours)
    assert with_adult_hours == pytest.approx(without, abs=TOLERANCE)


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
    alone = vermont({"child": child}, bill, 0, 2023)
    with_sibling = vermont({"child": child, "sibling": sibling}, bill, 0, 2023)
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
