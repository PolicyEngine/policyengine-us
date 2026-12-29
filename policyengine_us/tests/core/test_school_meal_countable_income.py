"""Check school meal income with generated households and model calculations."""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.simulations import SimulationBuilder
from policyengine_us.spm import share_spm_policy
from policyengine_us.system import system


YEAR = 2026
BUSINESS_SOURCES = (
    "self_employment_income",
    "sstb_self_employment_income",
    "rental_income",
    "farm_operations_income",
    "farm_rent_income",
    "partnership_s_corp_income",
    "estate_income",
)
# Each person's sources net within these income categories before the floor.
NET_INCOME_CATEGORIES = (
    ("self_employment_income", "sstb_self_employment_income"),
    ("rental_income", "farm_rent_income"),
    ("farm_operations_income",),
    ("partnership_s_corp_income",),
    ("estate_income",),
)
ADDED_CASH_SOURCES = (
    "alimony_income",
    "workers_compensation",
    "disability_benefits",
    "military_retirement_pay",
    "military_retirement_pay_survivors",
)
LEGACY_PERSON_SOURCES = (
    "employment_income",
    "self_employment_income",
    "sstb_self_employment_income",
    "dividend_income",
    "interest_income",
    "gi_cash_assistance",
    "child_support_received",
    "social_security",
    "ssi",
    "general_assistance",
    "pension_income",
    "survivor_benefits",
    "financial_assistance",
    "miscellaneous_income",
    "veterans_benefits",
    "total_unemployment_compensation",
    "strike_benefits",
    "rental_income",
    "retirement_distributions",
)
SETTINGS = dict(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)


CANONICAL_INPUTS = {
    "employment_income": "employment_income_before_lsr",
    "self_employment_income": "self_employment_income_before_lsr",
    "sstb_self_employment_income": "sstb_self_employment_income_before_lsr",
}


def _simulation(units):
    people = {}
    groups = {
        "families": {},
        "tax_units": {},
        "spm_units": {},
        "marital_units": {},
        "households": {},
    }
    for unit_index, unit in enumerate(units):
        members = []
        for person_index, inputs in enumerate(unit["people"]):
            name = f"person_{unit_index}_{person_index}"
            members.append(name)
            values = {"age": 35, "ssi": 0, **inputs}
            people[name] = {
                CANONICAL_INPUTS.get(source, source): {YEAR: value}
                for source, value in values.items()
            }
            groups["marital_units"][name] = {"members": [name]}
        for entity in ("families", "tax_units"):
            groups[entity][str(unit_index)] = {"members": members}
        groups["spm_units"][str(unit_index)] = {
            "members": members,
            "tanf": {YEAR: unit.get("tanf", 0)},
            **unit.get("meal_inputs", {}),
        }
        groups["households"][str(unit_index)] = {
            "members": members,
            "state_code": {YEAR: unit.get("state_code", "TN")},
        }
    builder = SimulationBuilder()
    builder.set_default_period(str(YEAR))
    simulation = builder.build_from_dict(
        share_spm_policy(system), {"people": people, **groups}
    )
    simulation.default_calculation_period = YEAR
    return simulation


def _income(units, variable="school_meal_countable_income"):
    simulation = _simulation(units)
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


amounts = st.integers(0, 20_000)
business_people = st.fixed_dictionaries(
    {
        "employment_income": amounts,
        **{source: st.integers(-20_000, 20_000) for source in BUSINESS_SOURCES},
    }
)


@settings(**SETTINGS)
@given(
    st.lists(st.lists(business_people, min_size=1, max_size=3), min_size=1, max_size=4)
)
def test_business_losses_cannot_offset_another_category_or_person(households):
    assert sorted(sum(NET_INCOME_CATEGORIES, ())) == sorted(BUSINESS_SOURCES)
    actual = _income([{"people": people} for people in households])
    wages = np.array(
        [sum(person["employment_income"] for person in people) for people in households]
    )
    business = np.array(
        [
            sum(
                max(sum(person[source] for source in category), 0)
                for person in people
                for category in NET_INCOME_CATEGORIES
            )
            for people in households
        ]
    )
    np.testing.assert_allclose(actual, wages + business, atol=0.01)
    assert np.all(actual >= wages)


@settings(**SETTINGS)
@given(
    source=st.sampled_from(ADDED_CASH_SOURCES),
    wages=amounts,
    initial=amounts,
    increase=st.integers(1, 20_000),
)
def test_increasing_included_cash_increases_income_by_the_same_amount(
    source, wages, initial, increase
):
    actual = _income(
        [
            {"people": [{"employment_income": wages, source: initial}]},
            {"people": [{"employment_income": wages, source: initial + increase}]},
        ]
    )
    np.testing.assert_allclose(actual, [wages + initial, wages + initial + increase])
    assert actual[1] - actual[0] == increase


@settings(**SETTINGS)
@given(
    st.lists(
        st.fixed_dictionaries(
            {"employment_income": amounts, "educational_assistance": amounts}
        ),
        min_size=1,
        max_size=4,
    )
)
def test_educational_assistance_does_not_change_school_meal_income(people):
    without_aid = [{**person, "educational_assistance": 0} for person in people]
    actual = _income([{"people": without_aid}, {"people": people}])
    expected = sum(person["employment_income"] for person in people)
    np.testing.assert_allclose(actual, [expected, expected], atol=0.01)


@settings(**SETTINGS)
@given(
    people=st.lists(
        st.fixed_dictionaries({source: amounts for source in LEGACY_PERSON_SOURCES}),
        min_size=1,
        max_size=3,
    ),
    tanf=amounts,
)
def test_unchanged_sources_keep_the_income_sum_from_main(people, tanf):
    # Sum the original person sources and add the SPM unit's TANF grant once.
    expected = sum(sum(person.values()) for person in people) + tanf
    actual = _income([{"people": people, "tanf": tanf}])
    np.testing.assert_allclose(actual, [expected], atol=0.01)


@settings(**SETTINGS)
@given(
    people=st.lists(
        st.fixed_dictionaries(
            {
                **{source: amounts for source in LEGACY_PERSON_SOURCES},
                "educational_assistance": amounts,
                **{source: st.integers(-20_000, 20_000) for source in BUSINESS_SOURCES},
                **{source: amounts for source in ADDED_CASH_SOURCES},
            }
        ),
        min_size=1,
        max_size=3,
    ),
    tanf=amounts,
)
def test_ancillary_income_measures_keep_the_original_source_sum(people, tanf):
    legacy_sum = (
        sum(
            sum(person[source] for source in LEGACY_PERSON_SOURCES)
            + person["educational_assistance"]
            for person in people
        )
        + tanf
    )
    alimony = sum(person["alimony_income"] for person in people)
    simulation = _simulation([{"people": people, "tanf": tanf}])
    for variable, expected in (
        ("csfp_countable_income", legacy_sum),
        ("tx_dta_csfp_countable_income", legacy_sum + alimony),
        ("ca_cvrp_countable_income", legacy_sum),
    ):
        actual = np.asarray(simulation.calculate(variable, YEAR), dtype=float)
        np.testing.assert_allclose(actual, [expected], atol=0.01)


# At 32 bits, $33,000 and $33,000 plus any of these cents add up to a cent too much.
MOVED_CENTS = (1, 26, 37, 51, 76, 87)


@pytest.mark.parametrize(
    "first, second",
    [
        ("taxable_interest_income", "tax_exempt_interest_income"),
        ("sstb_self_employment_income", "self_employment_income"),
    ],
)
def test_two_parts_of_a_source_add_up_to_the_cent(first, second):
    # The reduced-price limits of eight people: $100,178 through June 2026 and
    # $103,082 from July. Six Georgia children get 6 * 1,119.60 = 6,717.60 for
    # the year, or half of it from July.
    units, incomes, meals = [], [], []
    for limit, up_to, over in ((100_178, 6_717.60, 3_358.80), (103_082, 3_358.80, 0)):
        for cents in MOVED_CENTS:
            for extra in (-1, 0, 1):
                parts = {first: 33_000 + cents / 100, second: 33_000}
                wages = (100 * (limit - 66_000) - cents + extra) / 100
                parents = [{"employment_income": wages, **parts}, {}]
                children = [{"age": age} for age in range(7, 13)]
                units.append(
                    {
                        "people": parents + children,
                        "state_code": "GA",
                        "meal_inputs": {
                            "is_approved_for_free_or_reduced_price_school_meals": {
                                YEAR - 1: False
                            }
                        },
                    }
                )
                incomes.append(limit + extra / 100)
                meals.append(over if extra > 0 else up_to)
    simulation = _simulation(units)
    for variable, expected in (
        ("school_meal_countable_income", incomes),
        ("school_meal_net_subsidy", meals),
    ):
        actual = np.asarray(simulation.calculate(variable, YEAR), dtype=float)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=0.005)


def test_an_entered_total_replaces_its_parts():
    parts = {"taxable_interest_income": 33_000.01, "tax_exempt_interest_income": 33_000}
    total = {"interest_income": 40_000.37}
    actual = _income([{"people": [{**parts, **total}]}, {"people": [total]}])
    np.testing.assert_allclose(actual, [40_000.37, 40_000.37], rtol=0, atol=0.005)


def test_a_loss_lowers_only_its_own_source_to_the_cent():
    person = {
        "employment_income": 1_000.10,
        "self_employment_income": 60_000.37,
        "sstb_self_employment_income": -10_000.36,
        "rental_income": -33_000.01,
        "farm_rent_income": 3_000,
    }
    # 1,000.10 + (60,000.37 - 10,000.36) + 0 = 51,000.11.
    actual = _income([{"people": [person]}])
    np.testing.assert_allclose(actual, [51_000.11], rtol=0, atol=0.005)


def test_wages_too_large_for_cents_at_32_bits_stay_as_stored():
    # 132,000.37 is stored as 132,000.375. Rounding that up to 132,000.38 would
    # put this family a cent over $134,606, the limit for eleven people.
    people = [{"employment_income": 132_000.37}, {"employment_income": 2_605.63}]
    assert _income([{"people": people}])[0] == 134_606
