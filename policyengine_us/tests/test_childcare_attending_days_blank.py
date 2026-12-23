"""An omitted number of attendance days is not a reported zero.

`childcare_attending_days_per_month` stores an omitted entry as -0.0, which
equals zero in arithmetic. Nebraska reads the sign.

1. In every state but Nebraska, a household gets the same child care subsidies
   whether it reports zero days or leaves the days out.
2. In Nebraska, a family that reports zero days for its only child, who is in
   center care, gets nothing, whatever the bill.
3. In Nebraska, a child reported at zero days outside the home never changes
   what the state pays for a sibling's care.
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
def test_only_nebraska_tells_zero_days_from_days_left_out(schedule):
    child = {"age": 3, **schedule}
    blank = [{"state": s, "bill": 1_000, "children": [child]} for s in STATES]
    zero = [{**h, "children": [{**child, DAYS: 0}]} for h in blank]
    paid = subsidies([*blank, *zero])
    blank_paid, zero_paid = paid[: len(STATES)], paid[len(STATES) :]
    differs = np.abs(blank_paid - zero_paid) > TOLERANCE
    assert [s for s, d in zip(STATES, differs) if d] == ["NE"]
    assert zero_paid[STATES.index("NE")] == 0


ages = st.integers(min_value=0, max_value=12)
bills = st.integers(min_value=0, max_value=2_500)


@settings(max_examples=12, deadline=None)
@example(year=2026, age=4, bill=1_000, sibling_age=6, sibling_days=21)
@example(year=2025, age=0, bill=1_000, sibling_age=12, sibling_days=None)
@given(
    year=st.sampled_from([2025, 2026]),
    age=ages,
    bill=bills,
    sibling_age=ages,
    sibling_days=st.none() | st.integers(min_value=1, max_value=23),
)
def test_a_nebraska_child_at_zero_days_draws_and_changes_nothing(
    year, age, bill, sibling_age, sibling_days
):
    absent = {"age": age, DAYS: 0}
    sibling = {"age": sibling_age}
    if sibling_days is not None:
        sibling[DAYS] = sibling_days

    def paid(children):
        # Hold family size and eligibility fixed: only the child's days differ.
        household = {"state": "NE", "bill": bill, "income": 0, "children": children}
        return subsidies([household], year, "ne_child_care_subsidy", f"{year}-01")[0]

    assert paid([absent]) == 0
    assert paid([sibling, absent]) == pytest.approx(paid([sibling]), abs=TOLERANCE)
