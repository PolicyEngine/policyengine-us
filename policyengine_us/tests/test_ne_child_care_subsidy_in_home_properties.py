"""Nebraska pays one in-home provider for one family, when the rules allow it.

392 NAC 2-014.01 allows in-home care for a child with a verified special need,
a family that needs care during nontraditional hours, or "three or more
children in care". 4-003(C) limits an in-home provider to one family, and
DHHS's rate chart prices that provider at $13.50 an hour.

Every property fixes a zero family fee and treats the family as otherwise
eligible. Every person is a citizen, and the household enters each charge.

1. How a family divides its in-home provider's charge among the children whose
   in-home care the rules allow never changes the payment.
2. The payment for those children's in-home care never exceeds the charge. From
   January 2024, weekly entries alone cap payment at the longest authorization,
   with time and a half above 40 hours and 25 percent extra for each child
   with a special need. Without hours, January 2025 pays the bill and January 2026
   limits it to 60 plain hours plus any special needs increases.
3. In-home care that meets none of the conditions adds nothing to the payment.
4. Which provider a third child uses never changes whether the first two
   qualify for in-home care.
5. With daily schedules, paid hours lie between the paid equivalents of the
   longest authorization and the sum, each capped at 60 before overtime.
"""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

IN_HOME = "LICENSE_EXEMPT_IN_HOME"
OTHER_PROVIDERS = ["CENTER", "HOME_I_II", "LICENSE_EXEMPT_FAMILY_HOME"]
HOURLY_RATE = 13.5
TOLERANCE = 0.02


def nebraska(children, year, variable="ne_child_care_subsidy", nontraditional=False):
    month = f"{year}-01"
    people = {"parent": {"age": {year: 30}}}
    for i, child in enumerate(children):
        people[f"child_{i}"] = {
            "age": {year: child["age"]},
            "ne_dhhs_has_special_needs": {year: child.get("special_needs", False)},
            "ne_child_care_subsidy_provider_type": {month: child["provider"]},
            "childcare_hours_per_day": {year: child.get("daily", 0)},
            "childcare_days_per_week": {year: child.get("days", 0)},
            "pre_subsidy_childcare_expenses": {year: child.get("charge", 0) * 12},
        }
        if "daily" not in child:
            people[f"child_{i}"]["ne_child_care_subsidy_authorized_weekly_hours"] = {
                month: child.get("hours", 0)
            }
    members = list(people)
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": {"tax_unit": {"members": members}},
            "spm_units": {
                "spm_unit": {
                    "members": members,
                    "ne_child_care_subsidy_eligible": {month: True},
                    "ne_child_care_subsidy_countable_income": {month: 0},
                    "ne_child_care_subsidy_family_fee": {month: 0},
                    "ne_child_care_subsidy_nontraditional_hours": {
                        month: nontraditional
                    },
                }
            },
            "families": {"family": {"members": members}},
            "marital_units": {m: {"members": [m]} for m in members},
            "households": {
                "household": {"members": members, "state_name": {year: "NE"}}
            },
        }
    )
    return simulation.calculate(variable, month)


def paid_hours(hours):
    return min(hours, 40) + 1.5 * max(hours - 40, 0)


years = st.sampled_from([2025, 2026])
ages = st.integers(min_value=0, max_value=12)
hours = st.integers(min_value=0, max_value=60)
charges = st.integers(min_value=0, max_value=3_000)
in_home_children = st.lists(
    st.fixed_dictionaries(
        dict(
            age=ages,
            special_needs=st.booleans(),
            hours=hours,
            charge=charges,
            provider=st.just(IN_HOME),
        )
    ),
    min_size=3,
    max_size=4,
)


@settings(max_examples=15, deadline=None)
# One $1,000 charge entered on the first of three children, 20 hours a week.
@example(
    year=2026,
    children=[
        dict(age=2, special_needs=False, hours=20, charge=1_000, provider=IN_HOME),
        dict(age=3, special_needs=False, hours=20, charge=0, provider=IN_HOME),
        dict(age=4, special_needs=False, hours=0, charge=0, provider=IN_HOME),
    ],
)
@given(year=years, children=in_home_children)
def test_dividing_the_in_home_charge_never_changes_the_payment(year, children):
    total = sum(child["charge"] for child in children)
    paid = nebraska(children, year)[0]
    evenly = [{**child, "charge": total / len(children)} for child in children]
    assert nebraska(evenly, year)[0] == pytest.approx(paid, abs=TOLERANCE)

    longest = max(child["hours"] for child in children)
    increase = 0.25 * sum(child["special_needs"] for child in children)
    # Missing hours give no evidence of overtime.
    maximum = HOURLY_RATE * (paid_hours(longest) or 60) * 52 / 12 * (1 + increase)
    if year == 2025 and not longest:
        maximum = total
    assert paid == pytest.approx(min(total, maximum), abs=TOLERANCE)


@settings(max_examples=12, deadline=None)
# A toddler with 20 in-home hours a week beside a sibling in a center.
@example(year=2026, in_home_ages=[2], sibling_age=5, hours=20, charge=1_000)
@example(year=2025, in_home_ages=[2], sibling_age=5, hours=0, charge=1_000)
@example(year=2026, in_home_ages=[2, 3], sibling_age=13, hours=20, charge=1_000)
@given(
    year=years,
    in_home_ages=st.lists(ages, min_size=1, max_size=1),
    sibling_age=ages,
    hours=hours,
    charge=charges,
)
def test_in_home_care_that_meets_no_condition_adds_nothing(
    year, in_home_ages, sibling_age, hours, charge
):
    sibling = dict(age=sibling_age, provider="CENTER", charge=600)
    in_home = [
        dict(age=age, provider=IN_HOME, hours=hours, charge=charge)
        for age in in_home_ages
    ]
    alone = nebraska([sibling], year)[0]
    assert nebraska([sibling, *in_home], year)[0] == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=10, deadline=None)
@example(year=2026, provider="CENTER", third_age=5, special_needs=False)
@example(year=2025, provider="HOME_I_II", third_age=0, special_needs=False)
@example(year=2026, provider="CENTER", third_age=17, special_needs=True)
@example(year=2026, provider="CENTER", third_age=13, special_needs=False)
@given(
    year=years,
    provider=st.sampled_from(OTHER_PROVIDERS),
    third_age=st.integers(min_value=0, max_value=17),
    special_needs=st.booleans(),
)
def test_any_provider_counts_toward_three_children_in_care(
    year, provider, third_age, special_needs
):
    pair = [dict(age=2, provider=IN_HOME), dict(age=3, provider=IN_HOME)]
    allowed = [
        nebraska(
            [
                *pair,
                dict(age=third_age, special_needs=special_needs, provider=third),
            ],
            year,
            "ne_child_care_subsidy_in_home_care_allowed",
        )[1:3].tolist()
        for third in (IN_HOME, provider, "NONE")
    ]
    in_care = third_age <= 12 or special_needs
    assert allowed == [[in_care, in_care], [in_care, in_care], [False, False]]


@settings(max_examples=12, deadline=None)
@given(
    schedules=st.lists(
        st.tuples(st.integers(1, 20), st.integers(1, 7)), min_size=3, max_size=4
    )
)
def test_provider_hours_stay_within_child_authorizations(schedules):
    children = [
        dict(age=i + 1, provider=IN_HOME, daily=daily, days=days)
        for i, (daily, days) in enumerate(schedules)
    ]
    rates = nebraska(children, 2026, "ne_child_care_subsidy_maximum_provider_rate")
    provider_hours = rates[1:].sum() * 12 / (HOURLY_RATE * 52)
    authorized = [min(60, min(daily, 18) * days) for daily, days in schedules]
    assert paid_hours(max(authorized)) - 1e-5 <= provider_hours
    assert provider_hours <= paid_hours(min(60, sum(authorized))) + 1e-5
