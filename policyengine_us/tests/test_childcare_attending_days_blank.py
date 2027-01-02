"""An omitted number of attendance days is not a reported zero.

`childcare_attending_days_per_month` stores an omitted entry as -0.0, which
equals zero in arithmetic. Arkansas and Nebraska read the sign. Arkansas's School
Readiness Assistance pays by the day, so zero days pay nothing, and days left out are
estimated from the schedule.

1. In every state but Arkansas and Nebraska, a household gets the same child care subsidies
   whether it reports zero days or leaves the days out.
2. In Nebraska, a family that reports a child at zero days draws what it would
   if it reported that child as having no provider, whatever care the child's
   siblings use.
3. In Nebraska, a family whose only child is reported at zero days draws nothing.
"""

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

YEAR = 2026
STATES = (
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS "
    "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY"
).split()
DAYS = "childcare_attending_days_per_month"
TOLERANCE = 0.02


def subsidies(households, year=YEAR, variable="child_care_subsidies", period=None):
    """The payment for each household, all in one simulation."""
    situation = {
        entity: {}
        for entity in (
            "people",
            "tax_units",
            "spm_units",
            "families",
            "marital_units",
            "households",
        )
    }
    for i, household in enumerate(households):
        members = [f"parent_{i}"]
        situation["people"][members[0]] = {
            "age": {year: 30},
            "is_tax_unit_head": {year: True},
            "employment_income": {year: household.get("income", 18_000)},
            "weekly_hours_worked": {year: 40},
        }
        for j, child in enumerate(household["children"]):
            members.append(f"child_{i}_{j}")
            situation["people"][members[-1]] = {
                "is_tax_unit_dependent": {year: True},
                **{name: {year: value} for name, value in child.items()},
            }
            if "providers" in household:
                situation["people"][members[-1]][
                    "ne_child_care_subsidy_provider_type"
                ] = {period: household["providers"][j]}
        for entity in ("tax_units", "families"):
            situation[entity][f"{entity}_{i}"] = {"members": members}
        for member in members:
            situation["marital_units"][f"marital_{member}"] = {"members": [member]}
        situation["spm_units"][f"spm_unit_{i}"] = {
            "members": members,
            "spm_unit_pre_subsidy_childcare_expenses": {year: household["bill"] * 12},
        }
        situation["households"][f"household_{i}"] = {
            "members": members,
            "state_name": {year: household["state"]},
        }
    simulation = Simulation(situation=situation)
    return np.asarray(simulation.calculate(variable, period or year), dtype=float)


@pytest.mark.parametrize(
    "schedule",
    [
        {},
        {"childcare_hours_per_day": 8},
        {
            "childcare_hours_per_day": 8,
            "childcare_days_per_week": 5,
            "childcare_hours_per_week": 40,
        },
    ],
    ids=["no schedule", "daily hours", "full schedule"],
)
def test_only_two_states_tell_zero_days_from_days_left_out(schedule):
    child = {"age": 3, **schedule}
    blank = [{"state": s, "bill": 1_000, "children": [child]} for s in STATES]
    zero = [{**h, "children": [{**child, DAYS: 0}]} for h in blank]
    paid = subsidies([*blank, *zero])
    blank_paid, zero_paid = paid[: len(STATES)], paid[len(STATES) :]
    differs = np.abs(blank_paid - zero_paid) > TOLERANCE
    assert [s for s, d in zip(STATES, differs) if d] == ["AR", "NE"]
    assert zero_paid[STATES.index("AR")] == 0
    assert zero_paid[STATES.index("NE")] == 0


PROVIDERS = (
    "CENTER",
    "HOME_I_II",
    "LICENSE_EXEMPT_FAMILY_HOME",
    "LICENSE_EXEMPT_IN_HOME",
)


def nebraska_child(days_strategy, max_age=14):
    return st.fixed_dictionaries(
        dict(
            age=st.integers(min_value=0, max_value=max_age),
            special_needs=st.booleans(),
            provider=st.sampled_from(PROVIDERS),
            weekly_hours=st.none() | st.integers(min_value=1, max_value=60),
            days=days_strategy,
        )
    )


def nebraska(children, bill, year):
    """January payment to a parent who works full time for $18,000 a year."""
    month = f"{year}-01"
    entered = []
    for child in children:
        person = {
            "age": child["age"],
            "ne_dhhs_has_special_needs": child["special_needs"],
        }
        if child["weekly_hours"] is not None:
            person["childcare_hours_per_week"] = child["weekly_hours"]
        if child["days"] is not None:
            person[DAYS] = child["days"]
        entered.append(person)
    providers = [child["provider"] for child in children]
    household = {
        "state": "NE",
        "bill": bill,
        "children": entered,
        "providers": providers,
    }
    return subsidies([household], year, "ne_child_care_subsidy", month)[0]


TODDLER = dict(
    age=2,
    special_needs=False,
    provider="LICENSE_EXEMPT_IN_HOME",
    weekly_hours=20,
    days=None,
)
SCHOOL_AGE = dict(
    age=6, special_needs=False, provider="CENTER", weekly_hours=None, days=21
)
IN_CARE = st.none() | st.integers(min_value=1, max_value=23)


@settings(max_examples=12, deadline=None)
# One center sibling; two in-home siblings, who need a third child in care; and
# an in-home sibling with a special need beside an absent child with more hours.
@example(year=2026, bill=1_000, absent=SCHOOL_AGE, siblings=[SCHOOL_AGE])
@example(year=2025, bill=1_000, absent=SCHOOL_AGE, siblings=[TODDLER, TODDLER])
@example(year=2026, bill=1_000, absent=SCHOOL_AGE, siblings=[TODDLER, TODDLER])
@example(
    year=2026,
    bill=2_000,
    absent={**TODDLER, "special_needs": True, "weekly_hours": 40},
    siblings=[{**TODDLER, "special_needs": True, "weekly_hours": 10}],
)
@given(
    year=st.sampled_from([2025, 2026]),
    bill=st.integers(min_value=1, max_value=2_500),
    absent=nebraska_child(st.none()),
    siblings=st.lists(nebraska_child(IN_CARE), max_size=3),
)
def test_a_nebraska_child_at_zero_days_counts_as_having_no_provider(
    year, bill, absent, siblings
):
    at_zero_days = nebraska([{**absent, "days": 0}, *siblings], bill, year)
    no_provider = nebraska(
        [{**absent, "days": None, "provider": "NONE"}, *siblings], bill, year
    )
    assert at_zero_days == pytest.approx(no_provider, abs=TOLERANCE)
    if not siblings:
        assert at_zero_days == 0


@pytest.mark.parametrize("year", [2025, 2026])
def test_the_same_nebraska_child_draws_when_the_days_are_left_out(year):
    child = {**SCHOOL_AGE, "days": None}
    assert nebraska([child], 1_000, year) > 0
    assert nebraska([{**child, "days": 0}], 1_000, year) == 0
