"""Exhaustive checks of Head Start and school meal qualifying months.

One simulation holds every pattern of SNAP receipt over the twelve months of
2025 (4,096 patterns) at two incomes: one at the paid school meal tier and
one at the reduced-price tier. Each family has a parent, a five-year-old (of
Head Start age and in school) and a one-year-old (of Early Head Start age).
SNAP is the only assistance, so a family qualifies for Head Start and for
free school meals only in the months from its first month of SNAP.

Invariants:
- Months: a family with SNAP qualifies from its first month of SNAP through
  December, 12 - (first month's index) months, so later months never matter
  and adding a month of SNAP never lowers the count.
- Head Start and Early Head Start: the value is the full-year value times
  months / 12, and zero without SNAP.
- School meals: each value is the value without categorical eligibility
  plus months / 12 of the gain from a full year of it.
- Accounting: free plus reduced-price meals equal the net subsidy.
- Adding a month of SNAP, at fixed income, never lowers Head Start, Early
  Head Start, free meals or the subsidies. Reduced-price meals can fall, as
  free meals replace them.

Further cases use Core features that YAML cannot reach: a branch that
supplies an input after a value was calculated, and reforms that neutralize
or replace the school meal tier.
"""

from functools import lru_cache

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.model_api import Enum, SPMUnit, Variable
from policyengine_us.system import system
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
)
from policyengine_us.variables.gov.hhs.head_start.is_head_start_categorically_eligible import (
    HEAD_START_ASSISTANCE_AMOUNTS,
    HEAD_START_REPORTED_ASSISTANCE,
)

YEAR = 2025
MONTHS = [f"{YEAR}-{month:02d}" for month in range(1, 13)]
PATTERNS = np.arange(2**12)
# Earnings for three people at about 300% and 160% of the 2025 poverty
# guideline ($26,650): the paid and reduced-price school meal tiers.
INCOMES = [80_000, 42_640]
COUNT = len(INCOMES) * len(PATTERNS)
MEMBERS = ["parent", "child", "infant"]


def build_simulation():
    """Copy one family along an axis, then set each copy's income and SNAP."""
    situation = {
        "people": {
            "parent": {"age": {YEAR: 30}},
            "child": {"age": {YEAR: 5}},
            "infant": {"age": {YEAR: 1}},
        },
        "spm_units": {"spm_unit": {"members": MEMBERS}},
        "tax_units": {"tax_unit": {"members": MEMBERS}},
        "families": {"family": {"members": MEMBERS}},
        # Each person is a marital unit of one.
        "marital_units": {
            f"{person}_marital_unit": {"members": [person]} for person in MEMBERS
        },
        "households": {"household": {"members": MEMBERS, "state_code": {YEAR: "GA"}}},
        "axes": [
            [
                {
                    "name": "employment_income",
                    "min": 0,
                    "max": COUNT - 1,
                    "count": COUNT,
                    "period": YEAR,
                }
            ]
        ],
    }
    simulation = Simulation(situation=situation)
    # One copy per income and pattern, incomes outermost.
    income = np.repeat(INCOMES, len(PATTERNS)).astype(float)
    pattern = np.tile(PATTERNS, len(INCOMES))
    parent = np.tile([True, False, False], COUNT)
    simulation.set_input(
        "employment_income", YEAR, np.where(parent, np.repeat(income, 3), 0)
    )
    # SNAP is the only assistance.
    simulation.set_input("tanf", YEAR, np.zeros(COUNT))
    for index, month in enumerate(MONTHS):
        simulation.set_input("snap", month, 100.0 * (pattern >> index & 1))
        simulation.set_input("ssi", month, np.zeros(3 * COUNT))
    return simulation


def expected_months(pattern):
    """12 minus the index of the first month of SNAP; 12 without SNAP."""
    pattern = int(pattern)
    if pattern == 0:
        return 12
    first = (pattern & -pattern).bit_length() - 1
    return 12 - first


@pytest.fixture(scope="module")
def results():
    simulation = build_simulation()
    # The axis lays out each copy's parent, child and infant in turn, and
    # SPM units in copy order.
    age = np.asarray(simulation.calculate("age", YEAR))
    np.testing.assert_array_equal(age, np.tile([30, 5, 1], COUNT))
    spm_unit_of_person = simulation.populations["spm_unit"].members_entity_id
    np.testing.assert_array_equal(spm_unit_of_person, np.repeat(np.arange(COUNT), 3))

    def person(variable, role):
        return np.asarray(simulation.calculate(variable, YEAR))[role::3]

    def spm_unit(variable):
        return np.asarray(simulation.calculate(variable, YEAR))

    values = {
        "head_start_months": person("head_start_qualifying_months", 1),
        "early_head_start_months": person("head_start_qualifying_months", 2),
        "head_start": person("head_start", 1),
        "early_head_start": person("early_head_start", 2),
        "school_meal_months": spm_unit("school_meal_categorical_eligibility_months"),
        "free": spm_unit("free_school_meals"),
        "reduced": spm_unit("reduced_price_school_meals"),
        "net": spm_unit("school_meal_net_subsidy"),
        "daily": spm_unit("school_meal_daily_subsidy"),
    }
    # One row per income, one column per pattern.
    return {
        name: array.reshape(len(INCOMES), len(PATTERNS))
        for name, array in values.items()
    }


EXPECTED = np.array([expected_months(pattern) for pattern in PATTERNS])
HAS_SNAP = PATTERNS > 0
FULL_YEAR = PATTERNS == 2**12 - 1


def test_head_start_months_start_at_the_first_month_of_snap(results):
    for name in ["head_start_months", "early_head_start_months"]:
        for row in results[name]:
            np.testing.assert_array_equal(row, EXPECTED)


def test_adding_a_month_of_snap_never_lowers_the_months(results):
    # Families without SNAP do not qualify, so their months stay out.
    for months in results["head_start_months"]:
        for index in range(12):
            with_month = PATTERNS[HAS_SNAP] | (1 << index)
            assert (months[with_month] >= months[HAS_SNAP]).all()


def test_head_start_values_are_the_full_year_value_times_months(results):
    for name in ["head_start", "early_head_start"]:
        for row in results[name]:
            full = row[FULL_YEAR][0]
            assert full > 0
            expected = np.where(HAS_SNAP, full * EXPECTED / 12, 0)
            np.testing.assert_allclose(row, expected, rtol=1e-6, atol=1e-6)


def test_school_meal_months_match_head_start_months(results):
    for row in results["school_meal_months"]:
        np.testing.assert_array_equal(row, np.where(HAS_SNAP, EXPECTED, 0))


@pytest.mark.parametrize("name", ["free", "reduced", "net", "daily"])
def test_school_meal_values_weight_the_year_by_months(results, name):
    for row in results[name]:
        without = row[0]
        full_year = row[FULL_YEAR][0]
        share = np.where(HAS_SNAP, EXPECTED / 12, 0)
        expected = without + share * (full_year - without)
        np.testing.assert_allclose(row, expected, rtol=1e-6, atol=1e-6)


def test_free_and_reduced_meals_add_up_to_the_net_subsidy(results):
    np.testing.assert_allclose(
        results["free"] + results["reduced"], results["net"], rtol=1e-6, atol=1e-6
    )


def test_adding_a_month_of_snap_never_lowers_a_value(results):
    # Reduced-price meals are left out: free meals replace them in the months
    # SNAP adds, so they can fall.
    for name in ["head_start", "early_head_start", "free", "net", "daily"]:
        for row in results[name]:
            for index in range(12):
                with_month = PATTERNS | (1 << index)
                assert (row[with_month] >= row[PATTERNS] - 1e-6).all(), name


def test_full_year_and_no_snap_values_match_the_2025_rates(results):
    # The weighting test anchors on these values, so check every one against
    # the calendar 2025 contiguous rates: breakfast FREE 2.37, REDUCED 2.07,
    # PAID 0.39; lunch FREE 4.43, REDUCED 4.03, PAID 0.42; 180 school days.
    # They also guard the setup: without SNAP, the first income pays full
    # price and the second pays the reduced price.
    paid = 0.39 + 0.42
    free_year = (2.37 + 4.43 - paid) * 180
    reduced_year = (2.07 + 4.03 - paid) * 180
    full_year = {
        "daily": [2.37 + 4.43, 2.37 + 4.43],
        "net": [free_year, free_year],
        "free": [free_year, free_year],
        "reduced": [0, 0],
    }
    no_snap = {
        "daily": [paid, 2.07 + 4.03],
        "net": [0, reduced_year],
        "free": [0, 0],
        "reduced": [0, reduced_year],
    }
    for name, expected in full_year.items():
        np.testing.assert_allclose(
            results[name][:, FULL_YEAR].ravel(), expected, rtol=1e-6, atol=1e-6
        )
    for name, expected in no_snap.items():
        np.testing.assert_allclose(results[name][:, 0], expected, rtol=1e-6, atol=1e-6)


def supplied_eligibility_values():
    # A supplied eligibility keeps the whole year without reading any month,
    # so it gives the full-year value by a separate path.
    simulation = Simulation(
        situation={
            "people": {
                "child": {
                    "age": {YEAR: 5},
                    "is_head_start_eligible": {YEAR: True},
                },
                "infant": {
                    "age": {YEAR: 1},
                    "is_early_head_start_eligible": {YEAR: True},
                },
            },
            "households": {
                "household": {
                    "members": ["child", "infant"],
                    "state_code": {YEAR: "GA"},
                }
            },
        }
    )
    head_start = simulation.calculate("head_start", YEAR)[0]
    early_head_start = simulation.calculate("early_head_start", YEAR)[1]
    return head_start, early_head_start


def test_full_year_head_start_values_match_georgia_funding_per_child(results):
    # An anchor apart from the Head Start formulas: Georgia's 2025 spending
    # per enrolled child, $205,732,133.22 / 16,039 = $12,826.99 for Head
    # Start and $93,682,370.01 / 4,160 = $22,519.80 for Early Head Start
    # (the 2023-09-01 funding, uprated).
    p = system.parameters(f"{YEAR}-01-01").gov.hhs.head_start
    head_start = p.spending["GA"] / p.enrollment["GA"]
    early = p.early_head_start
    early_head_start = early.spending["GA"] / early.enrollment["GA"]
    np.testing.assert_allclose(
        [head_start, early_head_start], [12_826.99, 22_519.80], atol=0.01
    )
    np.testing.assert_allclose(
        results["head_start"][:, FULL_YEAR].ravel(), [head_start] * 2, rtol=1e-6
    )
    np.testing.assert_allclose(
        results["early_head_start"][:, FULL_YEAR].ravel(),
        [early_head_start] * 2,
        rtol=1e-6,
    )


def test_full_year_head_start_values_match_the_supplied_path(results):
    head_start, early_head_start = supplied_eligibility_values()
    assert head_start > 0 and early_head_start > 0
    np.testing.assert_allclose(
        results["head_start"][:, FULL_YEAR].ravel(), [head_start] * 2, rtol=1e-6
    )
    np.testing.assert_allclose(
        results["early_head_start"][:, FULL_YEAR].ravel(),
        [early_head_start] * 2,
        rtol=1e-6,
    )


CATEGORICAL_PROGRAMS = HEAD_START_ASSISTANCE_AMOUNTS + HEAD_START_REPORTED_ASSISTANCE


@pytest.mark.parametrize("program", CATEGORICAL_PROGRAMS)
def test_each_categorical_program_counts_from_its_first_month(program):
    # The months read the program lists that categorical eligibility reads.
    # A program the model measures by month, from October alone, gives three
    # months; one it measures by year gives the year. Earnings above the
    # income limit leave the program as the only route.
    members = ["parent", "child"]
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 80_000}},
                "child": {"age": {YEAR: 4}},
            },
            "spm_units": {"spm_unit": {"members": members}},
            "tax_units": {"tax_unit": {"members": members}},
            "families": {"family": {"members": members}},
            "marital_units": {
                f"{person}_marital_unit": {"members": [person]} for person in members
            },
            "households": {
                "household": {"members": members, "state_code": {YEAR: "GA"}}
            },
        }
    )
    system = simulation.tax_benefit_system
    monthly = system.get_variable(program).definition_period == "month"
    for name in CATEGORICAL_PROGRAMS:
        variable = system.get_variable(name)
        count = simulation.populations[variable.entity.key].count
        on = name == program

        def value(applies):
            if variable.value_type == bool:
                return np.full(count, applies)
            return np.full(count, 100.0 if applies else 0.0)

        if variable.definition_period == "month":
            for index, month in enumerate(MONTHS):
                simulation.set_input(name, month, value(on and index >= 9))
        else:
            simulation.set_input(name, YEAR, value(on))
    assert simulation.calculate("is_head_start_categorically_eligible", YEAR)[1]
    months = simulation.calculate("head_start_qualifying_months", YEAR)[1]
    assert months == (3 if monthly else 12)


OCTOBER = {month: 100 * month.endswith("-10") for month in MONTHS}


def head_start_family():
    """A four-year-old whose family qualifies through SNAP from October."""
    members = ["parent", "child"]
    return {
        "people": {
            "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 80_000}},
            "child": {"age": {YEAR: 4}},
        },
        "spm_units": {
            "spm_unit": {"members": members, "tanf": {YEAR: 0}, "snap": OCTOBER}
        },
        "households": {"household": {"members": members, "state_code": {YEAR: "GA"}}},
    }


def school_child(ratio, state="GA", **unit_inputs):
    """A schoolchild whose family qualifies through SNAP from October."""
    unit = {
        "members": ["child"],
        "school_meal_fpg_ratio": {YEAR: ratio},
        "tanf": {YEAR: 0},
        "snap": OCTOBER,
    }
    unit.update({name: {YEAR: value} for name, value in unit_inputs.items()})
    return {
        "people": {"child": {"age": {YEAR: 10}, "is_in_k12_school": {YEAR: True}}},
        "spm_units": {"spm_unit": unit},
        "households": {
            "household": {"members": ["child"], "state_code": {YEAR: state}}
        },
    }


# Each case calculates a value, then supplies, on a branch, inputs that the
# value's formulas test for. The formulas calculate each input before testing
# for it, so the branch drops the value and calculates it again.
BRANCH_CASES = {
    "categorical eligibility": (
        head_start_family,
        "head_start_qualifying_months",
        {"is_head_start_categorically_eligible": [True, True]},
        ["head_start_qualifying_months", "head_start"],
    ),
    "final eligibility": (
        head_start_family,
        "head_start_qualifying_months",
        {
            "is_head_start_eligible": [False, True],
            "is_early_head_start_eligible": [False, False],
        },
        ["head_start_qualifying_months", "head_start"],
    ),
    "daily subsidy": (
        lambda: school_child(1.6, school_meal_net_subsidy=1_000),
        "free_school_meals",
        {"school_meal_daily_subsidy": [6.80]},
        ["free_school_meals", "reduced_price_school_meals"],
    ),
    "paid daily subsidy": (
        lambda: school_child(3),
        "school_meal_net_subsidy",
        {"school_meal_paid_daily_subsidy": [0.81]},
        ["school_meal_daily_subsidy", "school_meal_net_subsidy"],
    ),
}


@pytest.mark.parametrize("case", BRANCH_CASES, ids=list(BRANCH_CASES))
def test_a_branch_that_supplies_an_input_matches_a_new_simulation(case):
    situation, first, inputs, compared = BRANCH_CASES[case]
    simulation = Simulation(situation=situation())
    simulation.calculate(first, YEAR)
    branch = simulation.get_branch("supplied")
    new = Simulation(situation=situation())
    for variable, value in inputs.items():
        branch.set_input(variable, YEAR, np.array(value))
        new.set_input(variable, YEAR, np.array(value))
    changed = False
    for variable in compared:
        expected = np.asarray(new.calculate(variable, YEAR))
        np.testing.assert_allclose(
            branch.calculate(variable, YEAR), expected, rtol=1e-6, atol=1e-6
        )
        changed = changed or not np.allclose(
            simulation.calculate(variable, YEAR), expected
        )
    # The inputs change some value, so the case tests the branch.
    assert changed


class neutralize_school_meal_tier(Reform):
    def apply(self):
        self.neutralize_variable("school_meal_tier")


class replace_school_meal_tier(Reform):
    def apply(self):
        class school_meal_tier(Variable):
            value_type = Enum
            possible_values = SchoolMealTier
            default_value = SchoolMealTier.PAID
            entity = SPMUnit
            definition_period = "year"
            label = "School meal tier"

            def formula(spm_unit, period, parameters):
                return np.full(spm_unit.count, SchoolMealTier.PAID)

        self.update_variable(school_meal_tier)


@lru_cache(maxsize=None)
def reformed_system(reform):
    """Built once per reform: constructing a reformed system takes seconds."""
    return CountryTaxBenefitSystem(reform=reform)


@pytest.fixture(scope="module", autouse=True)
def release_reformed_systems():
    """Release the reformed systems when the module ends, so the rest of the
    pytest process does not keep them resident."""
    yield
    reformed_system.cache_clear()


@pytest.mark.parametrize(
    "reform", [neutralize_school_meal_tier, replace_school_meal_tier]
)
def test_a_reformed_tier_keeps_the_full_year_value(reform):
    # Below the free income limit, SNAP from October changes no tier. Both
    # reforms give the paid tier, which the months before SNAP keep, so the
    # child gets nothing above the paid rates all year.
    simulation = Simulation(
        situation=school_child(1), tax_benefit_system=reformed_system(reform)
    )
    assert simulation.calculate("school_meal_net_subsidy", YEAR)[0] == 0
    assert simulation.calculate("school_meal_daily_subsidy", YEAR)[0] == pytest.approx(
        0.39 + 0.42
    )


def test_a_neutralized_tier_reads_no_puerto_rico_snap():
    # Puerto Rico has no SNAP region, so reading its SNAP raises. A
    # neutralized tier needs no categorical eligibility, so neither do the
    # months. Each household takes the contiguous rates and a $21,000
    # guideline, which Puerto Rico would otherwise lack.
    members = {"pr": "PR", "ga": "GA"}
    situation = {
        "people": {
            person: {"age": {YEAR: 10}, "is_in_k12_school": {YEAR: True}}
            for person in members
        },
        "spm_units": {
            f"{person}_unit": {
                "members": [person],
                "tanf": {YEAR: 0},
                "school_meal_fpg": {YEAR: 21_000},
            }
            for person in members
        },
        "households": {
            f"{person}_home": {
                "members": [person],
                "state_code": {YEAR: state},
                "state_group_str": {YEAR: "CONTIGUOUS_US"},
            }
            for person, state in members.items()
        },
    }
    simulation = Simulation(
        situation=situation,
        tax_benefit_system=reformed_system(neutralize_school_meal_tier),
    )
    np.testing.assert_array_equal(
        simulation.calculate("school_meal_net_subsidy", YEAR), [0, 0]
    )
