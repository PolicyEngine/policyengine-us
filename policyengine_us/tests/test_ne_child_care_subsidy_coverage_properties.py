"""Nebraska's child care subsidy pays only for the children the program covers.

392 NAC 1-001.04 and 2-004(E) limit the Child Care Subsidy program to the care
of children age 12 or younger and of children age 18 or younger with a special
need. 392 NAC 2-004(H) and 3-001.02(C) require an approved, enrolled provider.
3-004.01 pays the lesser of the provider's charge and the Department's maximum
rate, and 3-004.01(A) pays by attendance.

Every property fixes the family fee and treats the family as otherwise
eligible. Every person is a citizen and lives in one SPM unit. Each property
covers months before and after October 1, 2025, when the state's rate matrix
starts, except where it names one side. Only property 5 includes care in the
child's own home, which 392 NAC 2-014.01 limits.

1. Adding a person the program doesn't cover, or a covered 18-year-old, leaves
   the payment unchanged for the same bill when a covered child under 18 has a
   provider and isn't reported at zero attendance days.
2. A charge entered for a person the program doesn't cover adds nothing to the
   payment.
3. The payment is never negative and never exceeds the bill less the fee. It is
   zero when every covered child lacks a provider or is reported at zero
   attendance days. The other covered children share the bill, and from
   October 1, 2025, those whose days are left out draw their whole shares.
4. An only child with a special need who lives with a parent aged 30 gets the
   same payment at 18 as at 17, with or without a spouse the program doesn't
   cover, with school attendance and the other rate inputs held fixed.
5. Before October 1, 2025, changing the authorized rate unit leaves the payment
   unchanged for every provider type.
6. The payment for the children's bill doesn't depend on a parent's age from 13
   to 30, on other adults, or on whether the inputs link the parent to the
   children, when the parent has no special need.
"""

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

TOLERANCE = 0.01
# These providers use daily rates. In-home providers use an hourly rate and
# must meet one of 392 NAC 2-014.01's conditions.
PROVIDERS = ["CENTER", "HOME_I_II", "LICENSE_EXEMPT_FAMILY_HOME"]
BASE_AGE_LIMIT = 12
SPECIAL_NEEDS_AGE_LIMIT = 18


def nebraska(
    children,
    monthly_bill,
    monthly_fee,
    year=2026,
    parent_age=30,
    other_adult=None,
    linked=False,
    roles=True,
):
    """January payment for an SPM unit of one parent and these children.

    The other adult is the parent's spouse, a grandparent or an unmarried
    partner. A child's spouse shares the child's marital unit. When a child has
    a charge, the unit's bill is the sum of the charges.
    """
    month = f"{year}-01"
    people = {"parent": {"age": {year: parent_age}}}
    marital_units = {"parents": {"members": ["parent"]}}
    if linked:
        people["parent"]["own_children_in_household"] = {year: len(children)}
    if other_adult:
        ages = {"spouse": 19, "grandparent": 60, "partner": 17}
        people["other_adult"] = {"age": {year: ages[other_adult]}}
        if other_adult == "spouse":
            marital_units["parents"]["members"].append("other_adult")
        else:
            marital_units["others"] = {"members": ["other_adult"]}
    for name, child in children.items():
        person = {
            "age": {year: child["age"]},
            "ne_dhhs_has_special_needs": {year: child["special_needs"]},
            "ne_child_care_subsidy_provider_type": {month: child["provider"]},
        }
        if roles:
            person["is_tax_unit_dependent"] = {year: True}
        if child["days"] is not None:
            person["childcare_attending_days_per_month"] = {year: child["days"]}
        if "in_school" in child:
            person["is_in_k12_school"] = {year: child["in_school"]}
        if "rate_unit" in child:
            person["ne_child_care_subsidy_rate_unit"] = {month: child["rate_unit"]}
        if "charge" in child:
            person["pre_subsidy_childcare_expenses"] = {year: child["charge"] * 12}
        people[name] = person
        marital_units[name] = {"members": [name]}
        if child.get("spouse_age"):
            people[f"{name}_spouse"] = {"age": {year: child["spouse_age"]}}
            marital_units[name]["members"].append(f"{name}_spouse")
    members = list(people)
    unit = {
        "members": members,
        "ne_child_care_subsidy_eligible": {month: True},
        # Historical months compute the fee directly from income.
        "ne_child_care_subsidy_countable_income": {month: 0},
        "ne_child_care_subsidy_family_fee": {month: monthly_fee},
    }
    if monthly_bill is not None:
        unit["spm_unit_pre_subsidy_childcare_expenses"] = {year: monthly_bill * 12}
    situation = {
        "people": people,
        "tax_units": {"tax_unit": {"members": members}},
        "spm_units": {"spm_unit": unit},
        "families": {"family": {"members": members}},
        "marital_units": marital_units,
        "households": {"household": {"members": members, "state_name": {year: "NE"}}},
    }
    simulation = Simulation(situation=situation)
    return float(simulation.calculate("ne_child_care_subsidy", month)[0])


def covered(child):
    """Whether the rules cover the child: age limit and an approved provider."""
    age_eligible = child["age"] <= BASE_AGE_LIMIT or (
        child["special_needs"] and child["age"] <= SPECIAL_NEEDS_AGE_LIMIT
    )
    return age_eligible and child["provider"] != "NONE"


def paid_for(child):
    """Whether the state pays for the child: covered, and not at zero days."""
    return covered(child) and child["days"] != 0


days_in_care = st.none() | st.integers(min_value=1, max_value=23)
attendance_days = st.just(0) | days_in_care


def covered_children_with(days):
    return st.fixed_dictionaries(
        dict(
            age=st.integers(min_value=0, max_value=BASE_AGE_LIMIT),
            special_needs=st.booleans(),
            days=days,
            provider=st.sampled_from(PROVIDERS),
        )
    )


covered_children = covered_children_with(attendance_days)
children_in_care = covered_children_with(days_in_care)
teenagers = st.fixed_dictionaries(
    dict(
        age=st.integers(min_value=BASE_AGE_LIMIT + 1, max_value=17),
        special_needs=st.just(False),
        days=attendance_days,
        provider=st.sampled_from([*PROVIDERS, "NONE"]),
    )
)
children_without_provider = st.fixed_dictionaries(
    dict(
        age=st.integers(min_value=0, max_value=17),
        special_needs=st.booleans(),
        days=attendance_days,
        provider=st.just("NONE"),
    )
)
# Adults past the age limit: 18 or older without a special need, or 19 or
# older with one.
adults = st.one_of(
    st.fixed_dictionaries(
        dict(
            age=st.integers(min_value=18, max_value=22),
            special_needs=st.just(False),
            days=attendance_days,
            provider=st.sampled_from([*PROVIDERS, "NONE"]),
        )
    ),
    st.fixed_dictionaries(
        dict(
            age=st.integers(min_value=SPECIAL_NEEDS_AGE_LIMIT + 1, max_value=22),
            special_needs=st.just(True),
            days=attendance_days,
            provider=st.sampled_from([*PROVIDERS, "NONE"]),
        )
    ),
)
any_children = st.fixed_dictionaries(
    dict(
        age=st.integers(min_value=0, max_value=17),
        special_needs=st.booleans(),
        days=attendance_days,
        provider=st.sampled_from([*PROVIDERS, "NONE"]),
    )
)


covered_at_18 = st.fixed_dictionaries(
    dict(
        age=st.just(SPECIAL_NEEDS_AGE_LIMIT),
        special_needs=st.just(True),
        days=attendance_days,
        provider=st.sampled_from(PROVIDERS),
    )
)
years = st.sampled_from([2025, 2026])
amounts = st.integers(min_value=0, max_value=2_000)
fees = st.integers(min_value=0, max_value=500)


@settings(max_examples=15, deadline=None)
# A 3-year-old in 21 days of center care with a 15-year-old sibling; a sibling
# with no provider; a covered 18-year-old; and a 19-year-old with a special need.
@example(
    year=2026,
    child=dict(age=3, special_needs=False, days=21, provider="CENTER"),
    other=dict(age=15, special_needs=False, days=0, provider="CENTER"),
    bill=1_000,
    fee=0,
)
@example(
    year=2025,
    child=dict(age=8, special_needs=True, days=12, provider="HOME_I_II"),
    other=dict(age=5, special_needs=False, days=21, provider="NONE"),
    bill=600,
    fee=0,
)
@example(
    year=2026,
    child=dict(age=3, special_needs=False, days=21, provider="CENTER"),
    other=dict(age=18, special_needs=True, days=None, provider="CENTER"),
    bill=2_000,
    fee=0,
)
@example(
    year=2026,
    child=dict(age=0, special_needs=False, days=None, provider="CENTER"),
    other=dict(age=19, special_needs=True, days=0, provider="CENTER"),
    bill=1_000,
    fee=0,
)
@given(
    year=years,
    child=children_in_care,
    other=st.one_of(teenagers, children_without_provider, adults, covered_at_18),
    bill=amounts,
    fee=fees,
)
def test_one_bill_stays_with_the_covered_child_under_18(year, child, other, bill, fee):
    alone = nebraska({"child": child}, bill, fee, year)
    with_other = nebraska({"child": child, "other": other}, bill, fee, year)
    assert with_other == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=10, deadline=None)
# A 5-year-old with no provider and a 15-year-old, each with a $1,000 charge.
@example(
    year=2026,
    child=dict(age=3, special_needs=False, days=21, provider="CENTER"),
    other=dict(age=5, special_needs=False, days=None, provider="NONE"),
    charges=(1_000, 1_000),
    fee=0,
)
@example(
    year=2025,
    child=dict(age=3, special_needs=False, days=None, provider="CENTER"),
    other=dict(age=15, special_needs=False, days=None, provider="CENTER"),
    charges=(1_000, 1_000),
    fee=0,
)
@given(
    year=years,
    child=covered_children,
    other=st.one_of(teenagers, children_without_provider, adults),
    charges=st.tuples(amounts, amounts),
    fee=fees,
)
def test_an_uncovered_persons_charge_adds_nothing(year, child, other, charges, fee):
    child = {**child, "charge": charges[0]}
    other = {**other, "charge": charges[1]}
    alone = nebraska({"child": child}, None, fee, year)
    with_other = nebraska({"child": child, "other": other}, None, fee, year)
    assert with_other == pytest.approx(alone, abs=TOLERANCE)


@settings(max_examples=20, deadline=None)
@example(
    year=2026,
    children=[
        dict(age=3, special_needs=False, days=None, provider="CENTER"),
        dict(age=15, special_needs=True, days=None, provider="CENTER"),
        dict(age=15, special_needs=False, days=None, provider="CENTER"),
    ],
    share=1_000,
    fee=0,
)
@example(
    year=2026,
    children=[dict(age=10, special_needs=False, days=0, provider="NONE")],
    share=800,
    fee=0,
)
@example(
    year=2025,
    children=[
        dict(age=4, special_needs=False, days=0, provider="CENTER"),
        dict(age=4, special_needs=False, days=None, provider="CENTER"),
    ],
    share=100,
    fee=0,
)
# An only child reported at zero days, and one beside a sibling in care.
@example(
    year=2026,
    children=[dict(age=4, special_needs=False, days=0, provider="CENTER")],
    share=1_000,
    fee=0,
)
@example(
    year=2026,
    children=[
        dict(age=4, special_needs=False, days=0, provider="CENTER"),
        dict(age=6, special_needs=False, days=None, provider="HOME_I_II"),
    ],
    share=1_000,
    fee=100,
)
@given(
    year=years,
    children=st.lists(any_children, min_size=1, max_size=3),
    share=amounts,
    fee=fees,
)
def test_the_payment_stays_within_the_covered_childrens_bills(
    year, children, share, fee
):
    named = {f"child_{i}": child for i, child in enumerate(children)}
    n_paid = sum(paid_for(child) for child in children)
    # Before the rate matrix the fee comes from income, which is zero here.
    fee = fee if year == 2026 else 0
    paid = nebraska(named, share * max(n_paid, 1), fee, year)
    unpriced = sum(paid_for(child) and child["days"] is None for child in children)
    if year == 2025:
        unpriced = n_paid
    assert paid >= max(share * unpriced - fee, 0) - TOLERANCE
    assert paid <= max(share * n_paid - fee, 0) + TOLERANCE


@settings(max_examples=15, deadline=None)
# A $1,000 monthly bill with no schedule in each period, a priced schedule with
# a fee, and a 17-year-old spouse in each period.
@example(year=2025, days=None, provider="CENTER", spouse_age=None, bill=1_000, fee=0)
@example(year=2026, days=None, provider="CENTER", spouse_age=None, bill=1_000, fee=0)
@example(year=2026, days=21, provider="HOME_I_II", spouse_age=25, bill=1_000, fee=100)
@example(year=2025, days=None, provider="CENTER", spouse_age=17, bill=1_000, fee=0)
@example(year=2026, days=None, provider="CENTER", spouse_age=17, bill=1_000, fee=0)
@given(
    year=years,
    days=st.integers(min_value=0, max_value=23),
    provider=st.sampled_from(PROVIDERS),
    spouse_age=st.none() | st.integers(min_value=16, max_value=30),
    bill=amounts,
    fee=fees,
)
def test_a_child_with_a_special_need_gets_the_same_payment_at_18(
    year, days, provider, spouse_age, bill, fee
):
    def lone_child(age):
        # Both ages attend school, so they share the school-age rates.
        child = dict(
            age=age,
            special_needs=True,
            days=days,
            provider=provider,
            in_school=True,
            spouse_age=spouse_age,
        )
        return nebraska({"child": child}, bill, fee, year, roles=spouse_age is None)

    assert lone_child(18) == pytest.approx(lone_child(17), abs=TOLERANCE)


@settings(max_examples=3, deadline=None)
@example(year=2023, provider="CENTER", special_needs=False)
@example(year=2024, provider="HOME_I_II", special_needs=False)
@example(year=2024, provider="LICENSE_EXEMPT_FAMILY_HOME", special_needs=False)
@example(year=2025, provider="LICENSE_EXEMPT_IN_HOME", special_needs=True)
@example(year=2025, provider="LICENSE_EXEMPT_IN_HOME", special_needs=False)
@example(year=2025, provider="NONE", special_needs=False)
@given(
    year=st.integers(min_value=2023, max_value=2025),
    provider=st.sampled_from([*PROVIDERS, "LICENSE_EXEMPT_IN_HOME", "NONE"]),
    special_needs=st.booleans(),
)
def test_historical_payment_is_independent_of_rate_unit(year, provider, special_needs):
    child = {
        "age": 6,
        "special_needs": special_needs,
        "days": None,
        "provider": provider,
    }
    # An approved provider gets $1,200 / 12 - $0 = $100, otherwise $0. In-home
    # care for an only child needs a special need.
    unpaid = provider == "NONE" or (
        provider == "LICENSE_EXEMPT_IN_HOME" and not special_needs
    )
    expected = 0 if unpaid else 100
    for unit in ("PARTIAL_DAY", "FULL_DAY", "FULL_PLUS_PARTIAL", "HOUR", "NONE"):
        children = {"child": {**child, "rate_unit": unit}}
        assert nebraska(children, 100, 0, year) == pytest.approx(
            expected, abs=TOLERANCE
        )


@settings(max_examples=12, deadline=None)
# A baby whose 17-year-old parent has no link to them beside a grandparent, a
# spouse, a partner or nobody, and a priced schedule for two children.
@example(
    year=2026,
    parent_age=17,
    other_adult="grandparent",
    linked=False,
    roles=False,
    children=[dict(age=1, special_needs=False, days=None, provider="CENTER")],
    bill=1_000,
    fee=0,
)
@example(
    year=2025,
    parent_age=17,
    other_adult="spouse",
    linked=False,
    roles=False,
    children=[dict(age=1, special_needs=False, days=None, provider="CENTER")],
    bill=1_000,
    fee=0,
)
@example(
    year=2026,
    parent_age=17,
    other_adult="partner",
    linked=True,
    roles=False,
    children=[dict(age=1, special_needs=False, days=None, provider="CENTER")],
    bill=1_000,
    fee=0,
)
@example(
    year=2026,
    parent_age=16,
    other_adult=None,
    linked=False,
    roles=True,
    children=[
        dict(age=0, special_needs=False, days=21, provider="HOME_I_II"),
        dict(age=2, special_needs=True, days=10, provider="CENTER"),
    ],
    bill=1_500,
    fee=100,
)
@given(
    year=years,
    parent_age=st.integers(min_value=13, max_value=30),
    other_adult=st.sampled_from([None, "grandparent", "spouse", "partner"]),
    linked=st.booleans(),
    roles=st.booleans(),
    children=st.lists(covered_children, min_size=1, max_size=2),
    bill=amounts,
    fee=fees,
)
def test_a_parent_takes_no_share_of_the_bill_at_any_age(
    year, parent_age, other_adult, linked, roles, children, bill, fee
):
    named = {f"child_{i}": child for i, child in enumerate(children)}
    paid = nebraska(named, bill, fee, year, parent_age, other_adult, linked, roles)
    assert paid == pytest.approx(nebraska(named, bill, fee, year), abs=TOLERANCE)
