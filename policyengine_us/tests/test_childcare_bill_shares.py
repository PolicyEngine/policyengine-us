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
3. childcare_expenses, which deductions in other programs read, is the part for
   members under 18 less the subsidy. It leaves out an 18-year-old's part.

A second test runs a family whose only member in care is 18 through all 51
programs, with and without a bill. The bill moves its net income only through the
child care subsidy, and no deduction in another program picks the bill up. Texas is
the exception, because its programs read the whole bill whoever is in care.

A third test runs a year that starts in July, where an entered charge and a birthday
both fall in a period other than the calendar year.

YAML can pin one family in one state, but it can't draw the mix of members or
sweep every state's program in one simulation.
"""

import numpy as np
import pytest

from policyengine_us import Simulation
from test_child_care_subsidy_needs_care import STATES

hypothesis = pytest.importorskip("hypothesis")
st = pytest.importorskip("hypothesis.strategies")
example, given, settings = hypothesis.example, hypothesis.given, hypothesis.settings

YEAR = 2026
TOLERANCE = 0.01
NEEDS = (
    "is_disabled",
    "is_incapable_of_self_care",
    "has_developmental_delay",
    "is_under_court_supervision",
)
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
            "employment_income": {YEAR: unit.get("earnings", 12_000)},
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
            "state_code": {YEAR: states[i] if states else "OH"},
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
    if not any(sharers):  # The parent, 45, is always there to live with.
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
    for i, unit in enumerate(units):
        reference = reference_shares(unit)
        # 1. The parent, 45, takes nothing.
        assert shares[i] == pytest.approx([0, *reference], abs=TOLERANCE)
        # 2.
        expected_bill = unit["bill"] if any(reference) else 0
        assert sum(shares[i]) == pytest.approx(expected_bill, abs=TOLERANCE)
        # 3.
        minors_bill = sum(
            share
            for share, person in zip(reference, unit["members"])
            if person["age"] < 18
        )
        paid = max(minors_bill - unit["subsidy"], 0)
        assert expenses[i] == pytest.approx(paid, abs=TOLERANCE)


def test_an_18_year_olds_bill_moves_only_child_care_subsidies():
    """The teen is in secondary school and disabled, so cash aid is open to many of
    these families, and their earnings leave room for a deduction to raise it."""
    teen = {
        "age": 18,
        "needs": {"is_disabled", "is_under_court_supervision"},
        "own_tax_unit": False,
    }
    cases = [
        (state, earnings, bill)
        for state in STATES
        for earnings in (6_000, 24_000)
        for bill in (9_600, 0)
    ]
    units = [
        {"members": [teen], "bill": bill, "earnings": earnings}
        for _, earnings, bill in cases
    ]
    states = [state for state, _, _ in cases]
    simulation = Simulation(situation=build(units, states=states, subsidies=False))
    counted = simulation.calculate("household_child_care_subsidies", YEAR)
    net_income = simulation.calculate("household_net_income", YEAR, map_to="spm_unit")
    subsidies = simulation.calculate("child_care_subsidies", YEAR)
    deductions = {
        name: simulation.calculate(name, YEAR, map_to="spm_unit") for name in DEDUCTIONS
    }
    for i in range(0, len(cases), 2):  # each family with its bill, then without
        state, earnings, _ = cases[i]
        if state == "TX":
            continue
        for name, values in deductions.items():
            assert values[i] == pytest.approx(values[i + 1], abs=TOLERANCE), (
                name,
                state,
                earnings,
            )
        assert net_income[i] - net_income[i + 1] == pytest.approx(
            counted[i] - counted[i + 1], abs=0.1
        ), (state, earnings)
    paying = {case[0] for case, paid in zip(cases, subsidies) if case[2] and paid > 0}
    assert PAYING_FOR_18_YEAR_OLDS <= paying, PAYING_FOR_18_YEAR_OLDS - paying


# childcare_expenses, which most deductions read, and those that read each
# person's charge themselves.
DEDUCTIONS = (
    "childcare_expenses",
    "snap_dependent_care_deduction",
    "ma_eaedc_dependent_care_deduction_person",
    "ma_tafdc_dependent_care_deduction_person",
    "ok_tanf_dependent_care_deduction",
    "tx_fpp_dependent_care_deduction",
    "wi_cts_dependent_care_deduction",
)

# The states and DC whose own child care programs pay for this 18-year-old.
PAYING_FOR_18_YEAR_OLDS = set(
    "AL AR CA CO CT DC DE IA ID IL IN KS KY MD ME MI MO MS MT ND NE NJ NM NV NY "
    "OK PA RI SC SD TN TX VT WA WI".split()
)


@pytest.mark.parametrize("entered, expected", [(True, 1_200), (False, 0)])
def test_a_year_that_starts_in_july_reads_its_own_inputs(entered, expected):
    year = f"year:{YEAR}-07"
    teen = {"age": {year: 18}, "is_disabled": {year: True}}
    unit = {"child_care_subsidies": {year: 0}}
    if entered:
        teen["pre_subsidy_childcare_expenses"] = {year: 1_200}
    else:
        # 17 in the calendar year, so its January age would keep the split.
        teen["age"] = {str(YEAR): 17, year: 18}
        unit["spm_unit_pre_subsidy_childcare_expenses"] = {year: 1_200}
    members = ["parent", "teen"]
    simulation = Simulation(
        situation={
            "people": {"parent": {"age": {year: 45, str(YEAR): 45}}, "teen": teen},
            "tax_units": {"tax_unit": {"members": members}},
            "families": {"family": {"members": members}},
            "marital_units": {name: {"members": [name]} for name in members},
            "spm_units": {"spm_unit": {"members": members, **unit}},
            "households": {
                "household": {"members": members, "state_code": {year: "OH"}}
            },
        }
    )
    charge = simulation.calculate("pre_subsidy_childcare_expenses", year)
    assert charge == pytest.approx([0, 1_200])
    assert simulation.calculate("childcare_expenses", year) == pytest.approx([expected])
