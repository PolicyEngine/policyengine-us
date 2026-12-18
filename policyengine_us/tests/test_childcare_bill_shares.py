"""Invariants for whose care an SPM unit's pooled child care bill pays for.

Each family supplies one bill. Up to five families share a simulation, with the
members' ages, needs and tax units drawn at random:

1. Reference. Members under 18 share the bill equally. With none, the members
   45 CFR 98.20(a)(1)(ii) lets a state cover share it equally: under 19, and
   unable to care for themselves or under court supervision. The test writes that
   rule from the regulation, one family at a time, so a family whose result
   depended on its neighbors' bills would fail.
2. Either the shares sum to the bill, or no one can be in child care and they are
   all zero.
3. The family pays the bill less the subsidy. With no subsidy it pays the bill.
4. SNAP deducts the part that pays for a child or for someone who can't care for
   themselves, and none of the part for someone only under court supervision.

A second test runs one family through all 51 programs. YAML can pin one family in
one state, but it can't draw the mix of members or sweep every state's program in
one simulation.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.tools.social_security_inputs import _DATASET_INPUTS_ATTRIBUTE
from test_child_care_subsidy_needs_care import STATES

hypothesis = pytest.importorskip("hypothesis")
st = pytest.importorskip("hypothesis.strategies")
example, given, settings = hypothesis.example, hypothesis.given, hypothesis.settings

YEAR = 2026
TOLERANCE = 0.01
CANNOT_SELF_CARE = (
    "is_disabled",
    "is_incapable_of_self_care",
    "has_developmental_delay",
)
NEEDS = (*CANNOT_SELF_CARE, "is_under_court_supervision")
# Full-time care. Most programs pay nothing without reported hours.
SCHEDULE = {
    "childcare_hours_per_week": 30,
    "childcare_hours_per_day": 6,
    "childcare_days_per_week": 5,
    "childcare_attending_days_per_month": 21,
}


def people(ages, min_needs=0):
    person = st.fixed_dictionaries(
        {
            "age": ages,
            "needs": st.sets(st.sampled_from(NEEDS), min_size=min_needs, max_size=2),
            "own_tax_unit": st.booleans(),
        }
    )
    return st.lists(person, max_size=4)


family = st.fixed_dictionaries(
    {
        # Random ages almost always include someone under 18, so half the
        # families draw only people on either side of the age limit.
        "members": st.one_of(
            people(st.integers(0, 25)), people(st.sampled_from([18, 19]), min_needs=1)
        ),
        "bill": st.integers(0, 30_000),
        "subsidy": st.integers(0, 30_000),
    }
)


def build(units, states=None, subsidies=True):
    """One SPM unit per entry. Every input is set for every person and unit,
    because Core fills an input that only some of them supply with zeros."""
    people, tax_units, spm_units, families, marital_units, households = (
        {} for _ in range(6)
    )
    for i, unit in enumerate(units):
        members = [f"parent_{i}"]
        tax_unit = [members[0]]
        people[members[0]] = {
            "age": {YEAR: 45},
            "employment_income": {YEAR: 12_000},
            "weekly_hours_worked_before_lsr": {YEAR: 35},
            "weeks_worked": {YEAR: 52},
            "is_tax_unit_dependent": {YEAR: False},
            "is_in_secondary_school": {YEAR: False},
            "immigration_status": {YEAR: "CITIZEN"},
            **{name: {YEAR: 0} for name in SCHEDULE},
            **{need: {YEAR: False} for need in NEEDS},
        }
        for j, person in enumerate(unit["members"]):
            name = f"member_{i}_{j}"
            people[name] = {
                "age": {YEAR: person["age"]},
                "employment_income": {YEAR: 0},
                "weekly_hours_worked_before_lsr": {YEAR: 0},
                "weeks_worked": {YEAR: 0},
                "is_tax_unit_dependent": {YEAR: not person["own_tax_unit"]},
                "is_in_secondary_school": {YEAR: True},
                "immigration_status": {YEAR: "CITIZEN"},
                **{name: {YEAR: value} for name, value in SCHEDULE.items()},
                **{need: {YEAR: need in person["needs"]} for need in NEEDS},
            }
            members.append(name)
            if person["own_tax_unit"]:
                tax_units[f"own_{i}_{j}"] = {"members": [name]}
            else:
                tax_unit.append(name)
        tax_units[f"tax_unit_{i}"] = {"members": tax_unit}
        families[f"family_{i}"] = {"members": members}
        for name in members:
            marital_units[f"marital_{name}"] = {"members": [name]}
        spm_units[f"spm_unit_{i}"] = {
            "members": members,
            "spm_unit_pre_subsidy_childcare_expenses": {YEAR: unit["bill"]},
            "meets_ccdf_activity_test": {YEAR: True},
        }
        if subsidies:
            spm_units[f"spm_unit_{i}"]["child_care_subsidies"] = {YEAR: unit["subsidy"]}
        households[f"household_{i}"] = {
            "members": members,
            "state_code": {YEAR: states[i] if states else "TX"},
        }
    return {
        "people": people,
        "tax_units": tax_units,
        "families": families,
        "marital_units": marital_units,
        "spm_units": spm_units,
        "households": households,
    }


def reference_shares(unit):
    """The bill each member other than the parent takes, from the regulation."""
    members = unit["members"]
    sharers = [person["age"] < 18 for person in members]
    if not any(sharers):
        sharers = [person["age"] < 19 and bool(person["needs"]) for person in members]
    count = sum(sharers)
    return [unit["bill"] / count if shares else 0 for shares in sharers]


def per_unit(simulation, variable, units):
    values = np.asarray(simulation.calculate(variable, YEAR), dtype=float)
    start, result = 0, []
    for unit in units:
        size = 1 + len(unit["members"])
        result.append(values[start : start + size])
        start += size
    return result


def pinned(*members):
    """A family whose members have these ages and needs."""
    return {
        "members": [
            {"age": age, "needs": set(needs), "own_tax_unit": False}
            for age, needs in members
        ],
        "bill": 9_600,
        "subsidy": 2_000,
    }


COURT = ("is_under_court_supervision",)


# Random draws rarely reach these, and each one exercises a separate rule.
@example(
    [
        pinned((18, COURT)),
        pinned((18, COURT), (18, ["is_disabled"])),
        pinned((18, ["is_incapable_of_self_care"]), (8, [])),
        pinned((18, ["has_developmental_delay"]), (18, [])),
    ]
)
@settings(max_examples=20, deadline=None, derandomize=True)
@given(st.lists(family, min_size=1, max_size=5))
def test_the_bill_goes_to_the_members_it_pays_for(units):
    simulation = Simulation(situation=build(units))
    shares = per_unit(simulation, "pre_subsidy_childcare_expenses", units)
    expenses = simulation.calculate("childcare_expenses", YEAR)
    covered = simulation.calculate("dependent_care_share_of_childcare_bill", YEAR)
    deduction = simulation.calculate("snap_dependent_care_deduction", f"{YEAR}-01")
    counted = simulation.calculate("snap_expense_counted_share", f"{YEAR}-01")
    for i, unit in enumerate(units):
        reference = reference_shares(unit)
        # 1. The parent, 45, takes nothing.
        assert shares[i] == pytest.approx([0, *reference], abs=TOLERANCE)
        # 2.
        bill = sum(reference)
        expected_bill = unit["bill"] if any(reference) else 0
        assert sum(shares[i]) == pytest.approx(expected_bill, abs=TOLERANCE)
        # 3.
        paid = max(bill - unit["subsidy"], 0)
        assert expenses[i] == pytest.approx(paid, abs=TOLERANCE)
        # 4.
        deductible = sum(
            share
            for share, person in zip(reference, unit["members"])
            if person["age"] < 18 or person["needs"] & set(CANNOT_SELF_CARE)
        )
        if bill:
            assert covered[i] == pytest.approx(deductible / bill, abs=1e-6)
        assert deduction[i] == pytest.approx(
            paid * (deductible / bill if bill else 1) * counted[i] / 12, abs=TOLERANCE
        )


def test_every_state_shows_an_18_year_olds_bill():
    """With each state's own program paying, the family's expense is the rest."""
    bill = 9_600
    teen = {
        "age": 18,
        "needs": {"is_disabled", "is_under_court_supervision"},
        "own_tax_unit": False,
    }
    units = [{"members": [teen], "bill": bill} for _ in STATES]
    simulation = Simulation(situation=build(units, states=STATES, subsidies=False))
    subsidies = simulation.calculate("child_care_subsidies", YEAR)
    expenses = simulation.calculate("childcare_expenses", YEAR)
    for state, subsidy, expense in zip(STATES, subsidies, expenses):
        assert expense == pytest.approx(max(bill - subsidy, 0), abs=TOLERANCE), state
    # Where no program pays, the line above only restates the bill.
    paying = {state for state, subsidy in zip(STATES, subsidies) if subsidy > 0}
    assert PAYING_FOR_18_YEAR_OLDS <= paying, PAYING_FOR_18_YEAR_OLDS - paying


# The states and DC whose own child care programs pay for this 18-year-old.
PAYING_FOR_18_YEAR_OLDS = set(
    "AL AR CA CO CT DC DE IA ID IL IN KS KY MD ME MI MO MS MT ND NE NJ NM NV NY "
    "OK PA RI SC SD TN TX VT WA WI".split()
)


def test_a_dataset_keeps_the_reported_bill_of_an_18_year_old():
    """Survey families report what they paid, so a modeled subsidy doesn't
    reduce it. An 18-year-old who takes the bill keeps it, and a 19-year-old
    takes none."""
    units = [
        pinned((18, COURT)),
        pinned((18, ["is_disabled"])),
        pinned((19, COURT)),
    ]
    simulation = Simulation(situation=build(units))
    setattr(simulation, _DATASET_INPUTS_ATTRIBUTE, True)
    expenses = simulation.calculate("childcare_expenses", YEAR)
    assert expenses == pytest.approx([9_600, 9_600, 0], abs=TOLERANCE)
