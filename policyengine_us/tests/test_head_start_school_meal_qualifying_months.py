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
supplies an input after a value was calculated, reforms that neutralize,
update or replace the variables whose inputs keep the full year, a reform
that makes variables main leaves uncalculated read SNAP, a reform whose
changes take effect only from a later year, one that changes only
attributes and adds a parameter to the school meal program list, one that
adds a list-valued parameter to it, reforms that give reported SNAP receipt
a formula, adds, subtracts or a defined_for, one that gives it a formula
from the next year, one that makes SNAP a stock, and a reload of the tools
module.
"""

import importlib.util
import inspect
import sys
import types
from functools import lru_cache

import numpy as np
import pytest
from policyengine_core.holders import set_input_divide_by_period
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.model_api import FLOW, STOCK, Enum, Person, SPMUnit, Variable
from policyengine_us.system import system
import policyengine_us.tools.general as general
from policyengine_us.tools.general import _model_class, reform_changed_variable
from policyengine_us.variables.gov.usda.school_meals.school_meal_tier import (
    SchoolMealTier,
    school_meal_tier as declared_school_meal_tier,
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
        # Florida leaves the reduced-price copays to families. Georgia pays them.
        "households": {"household": {"members": MEMBERS, "state_code": {YEAR: "FL"}}},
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


def supplied_eligibility_values(state="FL"):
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
                    "state_code": {YEAR: state},
                }
            },
        }
    )
    head_start = simulation.calculate("head_start", YEAR)[0]
    early_head_start = simulation.calculate("early_head_start", YEAR)[1]
    return head_start, early_head_start


def test_full_year_head_start_values_match_georgia_funding_per_child():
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
        supplied_eligibility_values("GA"), [head_start, early_head_start], rtol=1e-6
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


def school_child(ratio, state="FL", year=YEAR, **unit_inputs):
    """A schoolchild whose family qualifies through SNAP from October."""
    unit = {
        "members": ["child"],
        "school_meal_fpg_ratio": {year: ratio},
        "tanf": {year: 0},
        "snap": {f"{year}-{month:02d}": 100 * (month == 10) for month in range(1, 13)},
    }
    unit.update({name: {year: value} for name, value in unit_inputs.items()})
    return {
        "people": {"child": {"age": {year: 10}, "is_in_k12_school": {year: True}}},
        "spm_units": {"spm_unit": unit},
        "households": {
            "household": {"members": ["child"], "state_code": {year: state}}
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
        "head_start",
        {"is_head_start_eligible": [False, True]},
        ["head_start"],
    ),
    "daily subsidy": (
        lambda: school_child(1.6, school_meal_net_subsidy=1_000),
        "free_school_meals",
        {"school_meal_daily_subsidy": [6.80]},
        ["free_school_meals", "reduced_price_school_meals"],
    ),
    "daily subsidy, reduced-price meals first": (
        lambda: school_child(1.6, school_meal_net_subsidy=1_000),
        "reduced_price_school_meals",
        {"school_meal_daily_subsidy": [6.80]},
        ["free_school_meals", "reduced_price_school_meals"],
    ),
    "paid daily subsidy": (
        lambda: school_child(3),
        "school_meal_net_subsidy",
        {"school_meal_paid_daily_subsidy": [0.81]},
        ["school_meal_daily_subsidy", "school_meal_net_subsidy"],
    ),
    "free meals": (
        lambda: school_child(1.6),
        "reduced_price_school_meals",
        {"free_school_meals": [0.0]},
        ["reduced_price_school_meals"],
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


def test_an_abolished_free_meal_value_keeps_the_year_split():
    # A parameter reform that abolishes free meals changes them, so
    # reduced-price meals keep the year's split, as on main. SNAP from
    # October makes the tier free for the year, so the family gets no
    # reduced-price meals and no approval.
    simulation = Simulation(
        situation=school_child(1.6, school_meal_net_subsidy=1_000),
        reform={"gov.abolitions.free_school_meals": {"2025-01-01.2100-12-31": True}},
    )
    assert simulation.calculate("reduced_price_school_meals", YEAR)[0] == 0
    # Keeping the year with a supplied net subsidy, reduced-price meals need
    # neither the daily subsidy nor the months.
    assert uncalculated(
        simulation,
        "free_school_meals",
        "school_meal_daily_subsidy",
        "school_meal_categorical_eligibility_months",
    )
    assert simulation.calculate("free_school_meals", YEAR)[0] == 0
    assert not simulation.calculate(
        "is_approved_for_free_or_reduced_price_school_meals", YEAR
    )[0]


def uncalculated(simulation, *variables):
    """Whether the simulation holds no value of any of these variables."""
    return not any(
        simulation.get_holder(variable).get_known_periods() for variable in variables
    )


def test_supplied_free_meals_keep_reduced_price_meals_off_the_months():
    # With free meals and the net subsidy supplied, reduced-price meals keep
    # the year's split, as on main, so they calculate neither the daily
    # subsidy nor the months, which read every month's receipt. SNAP from
    # October makes the tier free for the year, so reduced-price meals are
    # zero.
    simulation = Simulation(
        situation=school_child(1.6, free_school_meals=0, school_meal_net_subsidy=1_000)
    )
    assert simulation.calculate("reduced_price_school_meals", YEAR)[0] == 0
    assert uncalculated(
        simulation,
        "school_meal_daily_subsidy",
        "school_meal_paid_daily_subsidy",
        "school_meal_categorical_eligibility_months",
    )


def paid_school_meal_tier():
    class school_meal_tier(Variable):
        value_type = Enum
        possible_values = SchoolMealTier
        default_value = SchoolMealTier.PAID
        entity = SPMUnit
        definition_period = "year"
        label = "School meal tier"

        def formula(spm_unit, period, parameters):
            return np.full(spm_unit.count, SchoolMealTier.PAID)

    return school_meal_tier


PAID_TIER_FORMULA = paid_school_meal_tier().formula


def always_eligible(name, entity):
    """A variable class named name whose formula makes everyone eligible."""

    def formula(population, period, parameters):
        return np.ones(population.count, dtype=bool)

    return type(
        name,
        (Variable,),
        {
            "value_type": bool,
            "entity": entity,
            "definition_period": "year",
            "label": name,
            "formula": formula,
        },
    )


class replace_tier_and_head_start_categorical_eligibility(Reform):
    def apply(self):
        # Core gives the model's own tier this module name, and a reform's
        # class can declare it too.
        tier = paid_school_meal_tier()
        tier.module_name = "gov.usda.school_meals.school_meal_tier"
        self.replace_variable(tier)
        self.replace_variable(
            always_eligible("is_head_start_categorically_eligible", Person)
        )


class update_eligibility_and_neutralize_daily_subsidy(Reform):
    def apply(self):
        self.update_variable(always_eligible("is_head_start_eligible", Person))
        self.update_variable(
            always_eligible("meets_school_meal_categorical_eligibility", SPMUnit)
        )
        self.neutralize_variable("school_meal_daily_subsidy")


class read_snap_now_and_change_more_from_2026(Reform):
    """Makes two variables that Head Start and free meals need not calculate
    read SNAP, which raises for the Puerto Rico home in
    puerto_rico_and_georgia(): its SNAP region doesn't exist. From 2026 only,
    it also changes Head Start eligibility and the tier and abolishes the paid
    daily subsidy."""

    def apply(self):
        class is_early_head_start_eligible(Variable):
            def formula(person, period, parameters):
                return person.spm_unit("snap", period.first_month) > 0

        class school_meal_daily_subsidy(Variable):
            def formula(spm_unit, period, parameters):
                return 6.80 + 0.01 * spm_unit("snap", period.first_month)

        class is_head_start_eligible(Variable):
            def formula_2026_01_01(person, period, parameters):
                return np.zeros(person.count, dtype=bool)

        class school_meal_tier(Variable):
            def formula_2026_01_01(spm_unit, period, parameters):
                return np.full(spm_unit.count, SchoolMealTier.PAID)

        def abolish_paid_daily_subsidy(parameters):
            parameters.gov.abolitions.school_meal_paid_daily_subsidy.update(
                start=instant("2026-01-01"), stop=instant("2100-12-31"), value=True
            )
            return parameters

        self.update_variable(is_early_head_start_eligible)
        self.update_variable(school_meal_daily_subsidy)
        self.update_variable(is_head_start_eligible)
        self.update_variable(school_meal_tier)
        self.modify_parameters(abolish_paid_daily_subsidy)


class end_eligibility_order_daily_subsidy_and_add_a_parameter_route(Reform):
    """Changes only attributes: Head Start eligibility ends at the end of
    2025, and the daily subsidy needs household net income first, which
    raises if anything calculates it before then. It also adds the federal
    universal free meals parameter to the programs that give school meal
    categorical eligibility, and makes it true from 2026."""

    def apply(self):
        class is_head_start_eligible(Variable):
            end = "2025-12-31"

        class school_meal_daily_subsidy(Variable):
            requires_computation_after = "household_net_income"

        def add_parameter_route(parameters):
            p = parameters.gov.usda.school_meals
            programs = p.categorical_eligibility("2025-01-01")
            p.categorical_eligibility.update(
                start=instant("2025-01-01"),
                stop=instant("2100-12-31"),
                value=[*programs, "gov.usda.school_meals.federal_universal_free_meals"],
            )
            p.federal_universal_free_meals.update(
                start=instant("2026-01-01"), stop=instant("2100-12-31"), value=True
            )
            return parameters

        self.update_variable(is_head_start_eligible)
        self.update_variable(school_meal_daily_subsidy)
        self.modify_parameters(add_parameter_route)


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


# The variables whose supplied inputs, or changes by a reform, keep the full
# year, and the ones each reform changes.
GATED = {
    "school_meal_tier",
    "school_meal_breakfast_tier",
    "school_meal_lunch_tier",
    "school_meal_child_breakfast_tier",
    "school_meal_child_lunch_tier",
    "school_meal_daily_subsidy",
    "school_meal_paid_daily_subsidy",
    "meets_school_meal_categorical_eligibility",
    "is_head_start_categorically_eligible",
    "is_head_start_eligible",
    "is_early_head_start_eligible",
}
CHANGED = {
    replace_tier_and_head_start_categorical_eligibility: {
        "school_meal_tier",
        "is_head_start_categorically_eligible",
    },
    update_eligibility_and_neutralize_daily_subsidy: {
        "is_head_start_eligible",
        "meets_school_meal_categorical_eligibility",
        "school_meal_daily_subsidy",
    },
    read_snap_now_and_change_more_from_2026: {
        "is_early_head_start_eligible",
        "school_meal_daily_subsidy",
    },
    end_eligibility_order_daily_subsidy_and_add_a_parameter_route: {
        "school_meal_daily_subsidy",
    },
}
# What the last reform also changes from 2026 only.
CHANGED_FROM_2026 = {
    "is_head_start_eligible",
    "school_meal_tier",
    "school_meal_paid_daily_subsidy",
}


def test_reforms_mark_only_the_variables_they_change():
    assert not [name for name in GATED if reform_changed_variable(system, name, YEAR)]
    for reform, changed in CHANGED.items():
        reformed = reformed_system(reform)
        assert {
            name for name in GATED if reform_changed_variable(reformed, name, YEAR)
        } == changed
    reformed = reformed_system(read_snap_now_and_change_more_from_2026)
    assert {
        name for name in GATED if reform_changed_variable(reformed, name, 2026)
    } == CHANGED[read_snap_now_and_change_more_from_2026] | CHANGED_FROM_2026


def test_a_reform_from_2026_keeps_the_months_in_2025():
    # Head Start eligibility changes only from 2026, so in 2025 the months
    # still start in October: three twelfths of Georgia's $12,826.99.
    simulation = reformed_simulation(
        read_snap_now_and_change_more_from_2026, head_start_family()
    )
    assert simulation.calculate("head_start", YEAR)[1] == pytest.approx(
        12_826.99 * 3 / 12, abs=0.01
    )


def test_an_end_date_after_the_year_keeps_the_months():
    # Head Start eligibility keeps the model's formula through 2025, so the
    # months still start in October: three twelfths of $12,826.99.
    reformed = reformed_system(
        end_eligibility_order_daily_subsidy_and_add_a_parameter_route
    )
    assert reform_changed_variable(reformed, "is_head_start_eligible", 2026)
    simulation = Simulation(situation=head_start_family(), tax_benefit_system=reformed)
    assert simulation.calculate("head_start", YEAR)[1] == pytest.approx(
        12_826.99 * 3 / 12, abs=0.01
    )


def test_a_prerequisite_on_the_daily_subsidy_keeps_it_uncalculated():
    # The daily subsidy now needs household net income first. The reform
    # changes it, so free and reduced-price meals keep the full year without
    # calculating it, and with the supplied tiers and net subsidies they
    # match main.
    simulation = Simulation(
        situation=puerto_rico_and_georgia_with_supplied_values(),
        tax_benefit_system=reformed_system(
            end_eligibility_order_daily_subsidy_and_add_a_parameter_route
        ),
    )
    np.testing.assert_allclose(
        simulation.calculate("free_school_meals", YEAR), [1_000, 1_000]
    )
    np.testing.assert_array_equal(
        simulation.calculate("reduced_price_school_meals", YEAR), [0, 0]
    )


def test_a_parameter_in_the_program_list_covers_the_year_while_true():
    # Core adds a list entry that names a parameter as the parameter's
    # value. For a family with SNAP from October, the parameter leaves the
    # months from October in 2025, where it is false, and covers the year in
    # 2026, where it is true.
    reformed = reformed_system(
        end_eligibility_order_daily_subsidy_and_add_a_parameter_route
    )
    for year, months in [(2025, 3), (2026, 12)]:
        simulation = Simulation(
            situation=school_child(3, year=year), tax_benefit_system=reformed
        )
        assert (
            simulation.calculate("school_meal_categorical_eligibility_months", year)[0]
            == months
        ), year


class OneVariableSystem:
    """Stands in for a tax-benefit system that holds one variable, without
    a variables directory, as a system Core builds as a Reform has none."""

    def __init__(self, variable):
        self.variable = variable

    def get_variable(self, name):
        return self.variable


def changed(variable, period=YEAR):
    return reform_changed_variable(OneVariableSystem(variable), variable.name, period)


def test_no_variable_the_model_loads_counts_as_changed():
    # The system points some inputs' uprating at per-capita series after
    # loading them, so the check takes uprating from the loaded variable.
    assert [
        name
        for name, variable in system.variables.items()
        if _model_class(type(variable)) and reform_changed_variable(system, name, YEAR)
    ] == []


def test_only_the_models_own_declaration_counts_as_unchanged():
    tier = system.get_variable("school_meal_tier")
    model_class = type(tier)
    assert not changed(tier)
    # The package declares the same class, so replacing or updating the
    # tier with it changes nothing.
    assert not changed(declared_school_meal_tier(baseline_variable=None))
    assert not changed(declared_school_meal_tier(baseline_variable=tier))
    # A replacement that copies the model class's namespace, module included,
    # or declares the package's module, is a reform's.
    paid = paid_school_meal_tier()
    copied = type(
        "school_meal_tier",
        model_class.__bases__,
        {**vars(model_class), "formula": paid.formula},
    )
    assert changed(copied(baseline_variable=None))
    paid.__module__ = declared_school_meal_tier.__module__
    assert changed(paid(baseline_variable=None))


def test_a_class_without_a_source_file_counts_as_changed(monkeypatch):
    # As in a notebook or `python -c`, where __main__ has no file.
    monkeypatch.setitem(sys.modules, "__main__", types.ModuleType("__main__"))
    interactive = paid_school_meal_tier()
    interactive.__module__ = "__main__"
    assert changed(interactive(baseline_variable=None))


def test_an_update_from_a_copy_of_the_model_file_counts_as_changed(monkeypatch):
    # A reform module that loads the model's file under its own name declares
    # the formula with the model's code, but that formula reads the reform
    # module's globals, which the reform can replace.
    spec = importlib.util.spec_from_file_location(
        "reform_school_meal_tier", inspect.getfile(declared_school_meal_tier)
    )
    copy = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, copy)
    spec.loader.exec_module(copy)
    tier = system.get_variable("school_meal_tier")
    assert copy.school_meal_tier.formula.__code__ == tier.get_formula(YEAR).__code__
    assert changed(copy.school_meal_tier(baseline_variable=tier))


def test_a_copy_of_a_model_formula_counts_as_changed():
    # A copy of the loaded formula keeps its code, names and module but reads
    # the globals it was given, here a tier helper that gives the paid tier.
    tier = system.get_variable("school_meal_tier")
    formula = tier.get_formula(YEAR)
    copy = types.FunctionType(
        formula.__code__,
        {**formula.__globals__, "compute_school_meal_tier": PAID_TIER_FORMULA},
        formula.__name__,
        formula.__defaults__,
        formula.__closure__,
    )
    copy.__qualname__ = formula.__qualname__
    assert copy.__module__ == formula.__module__
    update = type("school_meal_tier", (Variable,), {"formula": copy})
    assert changed(update(baseline_variable=tier))


def test_reloading_the_tools_keeps_the_model_classes():
    # A reload runs the module's code again in its own namespace. Running it
    # in a copy of that namespace leaves the module itself as it is.
    namespace = dict(vars(general))
    with open(general.__file__) as file:
        exec(compile(file.read(), general.__file__, "exec"), namespace)
    assert namespace["MODEL_VARIABLE_CLASSES"] is general.MODEL_VARIABLE_CLASSES
    assert not namespace["reform_changed_variable"](system, "head_start", YEAR)


def test_a_class_without_a_module_name_counts_as_changed():
    nameless = paid_school_meal_tier()
    nameless.__module__ = None
    assert changed(nameless(baseline_variable=None))


def test_a_change_to_a_loaded_variable_counts_as_changed():
    # The check compares with the declaration, so a copy of the loaded
    # variable that a caller changes counts, though it keeps the model's
    # class and has no baseline variable.
    daily = system.get_variable("school_meal_daily_subsidy").clone()
    assert not changed(daily)
    daily.requires_computation_after = "household_net_income"
    assert changed(daily)


def test_an_update_counts_as_changed_only_where_it_changes_the_calculation():
    tier = system.get_variable("school_meal_tier")

    def updated_tier(**attributes):
        return type("school_meal_tier", (Variable,), attributes)(baseline_variable=tier)

    # An update that changes only descriptions keeps the model's calculation,
    # even when it declares the tier's enum, which a reform imports as a copy
    # of the model's.
    assert not changed(
        updated_tier(
            value_type=Enum,
            possible_values=SchoolMealTier,
            default_value=SchoolMealTier.PAID,
            entity=SPMUnit,
            definition_period="year",
            label="Tier",
            documentation="The tier.",
            reference="https://www.ecfr.gov/current/title-7/section-245.6",
            unit="tier",
        )
    )
    # An end date changes nothing until the period starts after it, as Core
    # still calculates a year that starts before the end date.
    for end in ["2025-12-31", "2025-06-30"]:
        ending = updated_tier(end=end)
        assert not changed(ending, 2025), end
        assert changed(ending, 2026), end
    # Any other attribute changes the calculation, including those the
    # check has no name for.
    for attributes in [
        {"defined_for": "takes_up_school_meals_if_eligible"},
        {"requires_computation_after": "employment_income"},
        {"quantity_type": FLOW},
        {"exhaustive_parameter_dependencies": ["gov.usda.school_meals.amount"]},
        {"set_input": set_input_divide_by_period},
    ]:
        assert changed(updated_tier(**attributes)), attributes
    # Without a formula, only the end date shows the change: Core stores no
    # input for a period that starts after it, from the next day.
    receipt = system.get_variable("receives_snap")
    ending_input = type("receives_snap", (Variable,), {"end": "2025-12-31"})(
        baseline_variable=receipt
    )
    assert not changed(ending_input, 2025)
    assert changed(ending_input, 2026)
    # A quantity type changes how Core reads a month input for a year, as a
    # sum instead of the last month, even with the model's set_input.
    flow = type(
        "receives_snap",
        (Variable,),
        {"quantity_type": FLOW, "set_input": receipt.set_input},
    )(baseline_variable=receipt)
    assert changed(flow)
    # Core drops a defined_for that an update does not declare again, so an
    # update of free meals that declares only a label counts as changed.
    free = system.get_variable("free_school_meals")
    for attributes, expected in [
        ({"label": "Free meals"}, True),
        ({"label": "Free meals", "defined_for": free.defined_for}, False),
    ]:
        update = type("free_school_meals", (Variable,), attributes)
        assert changed(update(baseline_variable=free)) == expected, attributes


REPORTED_FROM_OCTOBER = {month: index >= 9 for index, month in enumerate(MONTHS)}


def puerto_rico_and_georgia():
    """A family in Puerto Rico and one in Georgia, each with a parent, a
    four-year-old and a schoolchild. The Georgia family reports SNAP from
    October.

    The Puerto Rico home has a SNAP region that doesn't exist, so
    calculating its SNAP raises. No family supplies SNAP amounts, which
    would give Puerto Rico a supplied zero, so a value these families
    calculate without raising reads no SNAP for Puerto Rico. Each household
    takes the contiguous school meal rates and a $21,000 guideline, which
    Puerto Rico would otherwise lack.
    """
    people, units, households = {}, {}, {}
    for state in ["PR", "GA"]:
        members = [f"{state}_parent", f"{state}_child", f"{state}_pupil"]
        people[members[0]] = {"age": {YEAR: 30}, "employment_income": {YEAR: 80_000}}
        people[members[1]] = {"age": {YEAR: 4}}
        people[members[2]] = {"age": {YEAR: 10}, "is_in_k12_school": {YEAR: True}}
        units[f"{state}_unit"] = {
            "members": members,
            "tanf": {YEAR: 0},
            "school_meal_fpg": {YEAR: 21_000},
            **({"receives_snap": REPORTED_FROM_OCTOBER} if state == "GA" else {}),
        }
        households[f"{state}_home"] = {
            "members": members,
            "state_code": {YEAR: state},
            "state_group_str": {YEAR: "CONTIGUOUS_US"},
            "snap_region_str": {YEAR: "NONE" if state == "PR" else "CONTIGUOUS_US"},
        }
    return {"people": people, "spm_units": units, "households": households}


def reformed_simulation(reform, situation):
    return Simulation(situation=situation, tax_benefit_system=reformed_system(reform))


def simulation_with(reform, situation):
    """A simulation on a reformed system that only one test uses, built
    without the cache, so that it goes when the test ends."""
    return Simulation(
        situation=situation, tax_benefit_system=CountryTaxBenefitSystem(reform=reform)
    )


def test_a_reform_that_changes_a_tier_keeps_the_year_and_reads_no_snap():
    # The reform gives the paid tier, which the months before October would
    # otherwise keep, so neither family gets anything above the paid rates.
    simulation = reformed_simulation(
        replace_tier_and_head_start_categorical_eligibility,
        puerto_rico_and_georgia(),
    )
    np.testing.assert_array_equal(
        simulation.calculate("school_meal_net_subsidy", YEAR), [0, 0]
    )
    np.testing.assert_allclose(
        simulation.calculate("school_meal_daily_subsidy", YEAR), [0.81, 0.81]
    )


def test_a_reform_that_changes_categorical_eligibility_keeps_the_year():
    simulation = reformed_simulation(
        replace_tier_and_head_start_categorical_eligibility,
        puerto_rico_and_georgia(),
    )
    np.testing.assert_array_equal(
        simulation.calculate("head_start_qualifying_months", YEAR), [12] * 6
    )
    # The Georgia four-year-old gets the full year's funding per child.
    assert simulation.calculate("head_start", YEAR)[4] == pytest.approx(
        12_826.99, abs=0.01
    )


def test_a_reform_that_changes_final_or_school_meal_eligibility_keeps_the_year():
    simulation = reformed_simulation(
        update_eligibility_and_neutralize_daily_subsidy, puerto_rico_and_georgia()
    )
    head_start = simulation.calculate("head_start", YEAR)
    assert head_start[1] > 0
    assert head_start[4] == pytest.approx(12_826.99, abs=0.01)
    np.testing.assert_array_equal(
        simulation.calculate("school_meal_categorical_eligibility_months", YEAR),
        [12, 12],
    )
    # As on main, the neutralized daily subsidy leaves each family the net of
    # zero less the $0.81 paid rate over 180 days.
    for variable, expected in [
        ("free_school_meals", -145.80),
        ("reduced_price_school_meals", 0),
        ("school_meal_net_subsidy", -145.80),
    ]:
        np.testing.assert_allclose(
            simulation.calculate(variable, YEAR), [expected] * 2, atol=0.01
        )


def test_a_reformed_daily_subsidy_keeps_reduced_price_meals_off_free_meals():
    # Where a reform changes a meal value, the weights keep the year without
    # testing for a supplied free meal value, so reduced-price meals do not
    # calculate free meals, as on main.
    simulation = reformed_simulation(
        update_eligibility_and_neutralize_daily_subsidy, puerto_rico_and_georgia()
    )
    np.testing.assert_array_equal(
        simulation.calculate("reduced_price_school_meals", YEAR), [0, 0]
    )
    assert uncalculated(simulation, "free_school_meals")


def test_a_reform_keeps_the_months_for_the_variables_it_leaves():
    # The reform leaves categorical eligibility, so the months still start in
    # October.
    simulation = reformed_simulation(
        update_eligibility_and_neutralize_daily_subsidy, head_start_family()
    )
    np.testing.assert_array_equal(
        simulation.calculate("head_start_qualifying_months", YEAR), [3, 3]
    )


def puerto_rico_and_georgia_with_supplied_values():
    """The families above, with supplied Head Start categorical and income
    eligibility, a supplied free tier and a supplied $1,000 net subsidy, so
    that main reads neither family's SNAP for Head Start or free meals."""
    situation = puerto_rico_and_georgia()
    for person in situation["people"].values():
        person["is_head_start_categorically_eligible"] = {YEAR: True}
        person["is_head_start_income_eligible"] = {YEAR: False}
    for unit in situation["spm_units"].values():
        unit["school_meal_tier"] = {YEAR: "FREE"}
        unit["school_meal_net_subsidy"] = {YEAR: 1_000}
    return situation


class report_snap_receipt_from_july(Reform):
    """Gives reported SNAP receipt a formula: true from July."""

    def apply(self):
        class receives_snap(Variable):
            def formula(spm_unit, period, parameters):
                return np.full(spm_unit.count, period.start.month >= 7)

        self.update_variable(receives_snap)


def receipt_family(**unit_inputs):
    """A parent earning $80,000, a four-year-old and a schoolchild in Georgia."""
    members = ["parent", "child", "pupil"]
    unit = {"members": members, "tanf": {YEAR: 0}, **unit_inputs}
    return {
        "people": {
            "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 80_000}},
            "child": {"age": {YEAR: 4}},
            "pupil": {"age": {YEAR: 10}, "is_in_k12_school": {YEAR: True}},
        },
        "spm_units": {"spm_unit": unit},
        "households": {"household": {"members": members, "state_code": {YEAR: "GA"}}},
    }


def known_periods(simulation, variable):
    return [
        str(period) for period in simulation.get_holder(variable).get_known_periods()
    ]


def test_a_reported_receipt_formula_covers_the_year_from_december():
    # The annual flags read reported receipt in December. Where a reform
    # gives it a formula, the months read it the same way: they calculate it
    # for December only and count it as covering the year.
    simulation = simulation_with(report_snap_receipt_from_july, receipt_family())
    assert simulation.calculate("head_start_qualifying_months", YEAR)[1] == 12
    assert (
        simulation.calculate("school_meal_categorical_eligibility_months", YEAR)[0]
        == 12
    )
    assert simulation.calculate("head_start", YEAR)[1] == pytest.approx(
        12_826.99, abs=0.01
    )
    whole_year = Simulation(
        situation=receipt_family(receives_snap={month: True for month in MONTHS})
    ).calculate("school_meal_net_subsidy", YEAR)[0]
    assert simulation.calculate("school_meal_net_subsidy", YEAR)[0] == pytest.approx(
        whole_year, abs=0.01
    )
    assert known_periods(simulation, "receives_snap") == [f"{YEAR}-12"]


class report_snap_receipt_from_last_months_snap(Reform):
    """Gives reported SNAP receipt a formula: SNAP in the month before."""

    def apply(self):
        class receives_snap(Variable):
            def formula(spm_unit, period, parameters):
                return spm_unit("snap", period.offset(-1)) > 0

        self.update_variable(receives_snap)


class define_snap_receipt_for_snap_eligibility(Reform):
    """Gives reported SNAP receipt a defined_for, which Core calculates for
    each month it reads receipt."""

    def apply(self):
        class receives_snap(Variable):
            defined_for = "is_snap_eligible"

        self.update_variable(receives_snap)


class add_snap_to_snap_receipt(Reform):
    """Gives reported SNAP receipt an ``adds`` of SNAP, which Core sums for
    each month it reads receipt."""

    def apply(self):
        class receives_snap(Variable):
            adds = ["snap"]

        self.update_variable(receives_snap)


class subtract_snap_from_snap_receipt(Reform):
    """Gives reported SNAP receipt a ``subtracts`` of SNAP, which Core sums
    for each month it reads receipt."""

    def apply(self):
        class receives_snap(Variable):
            subtracts = ["snap"]

        self.update_variable(receives_snap)


class report_no_snap_receipt_from_july(Reform):
    """Gives reported SNAP receipt a formula that starts in July 2025."""

    def apply(self):
        class receives_snap(Variable):
            def formula_2025_07_01(spm_unit, period, parameters):
                return np.zeros(spm_unit.count, dtype=bool)

        self.update_variable(receives_snap)


class report_no_snap_receipt_until_june(Reform):
    """Gives reported SNAP receipt a formula that ends in June 2025."""

    def apply(self):
        class receives_snap(Variable):
            end = "2025-06-30"

            def formula(spm_unit, period, parameters):
                return np.zeros(spm_unit.count, dtype=bool)

        self.update_variable(receives_snap)


class report_snap_receipt_from_the_next_year(Reform):
    """Gives reported SNAP receipt a formula from 2026, which raises if Core
    runs it."""

    def apply(self):
        class receives_snap(Variable):
            def formula_2026(spm_unit, period, parameters):
                raise AssertionError(f"receipt calculated for {period}")

        self.update_variable(receives_snap)


class make_snap_a_stock(Reform):
    """Makes SNAP a stock, which Core reads for a year as its last month."""

    def apply(self):
        class snap(Variable):
            quantity_type = STOCK
            defined_for = "takes_up_snap_if_eligible"

        self.update_variable(snap)


SNAP_FROM_OCTOBER = {month: 100 * (month == f"{YEAR}-10") for month in MONTHS}


def puerto_rico_and_georgia_since_2024(snap, receipt=None):
    """The Puerto Rico and Georgia families, declaring their states and SNAP
    regions for 2024 as well. The Puerto Rico home's SNAP region doesn't
    exist in either year, so that SNAP for a 2024 month raises there too. The
    Georgia family takes the SNAP and the reported receipt given by month,
    and the Puerto Rico family zero and false for the same months."""
    situation = puerto_rico_and_georgia()
    for state in ["PR", "GA"]:
        unit = situation["spm_units"][f"{state}_unit"]
        unit["snap"] = {
            month: amount * (state == "GA") for month, amount in snap.items()
        }
        unit.pop("receives_snap", None)
        if receipt is not None:
            unit["receives_snap"] = {
                month: value and state == "GA" for month, value in receipt.items()
            }
        home = situation["households"][f"{state}_home"]
        for variable in ["state_code", "snap_region_str"]:
            value = home[variable][YEAR]
            home[variable] = {YEAR - 1: value, YEAR: value}
    return situation


@pytest.mark.parametrize(
    "reform, receipt, months, stored",
    [
        # December's receipt reads November's SNAP, which each family
        # supplies; January's would read December 2024's. The Georgia family
        # qualifies from its October SNAP.
        (report_snap_receipt_from_last_months_snap, None, 3, [f"{YEAR}-12"]),
        # Core calculates SNAP eligibility for each month of receipt it reads.
        # The Georgia family reports receipt in December, which covers the
        # year.
        (
            define_snap_receipt_for_snap_eligibility,
            {f"{YEAR}-12": True},
            12,
            [f"{YEAR}-12"],
        ),
        # Core sums each month of SNAP it reads receipt for. The Georgia
        # family qualifies from its October SNAP.
        (add_snap_to_snap_receipt, None, 3, [f"{YEAR}-12"]),
        (subtract_snap_from_snap_receipt, None, 3, [f"{YEAR}-12"]),
        # A formula in effect for only part of the year counts too, whether
        # it starts or ends during the year. Core gives December the default
        # and stores nothing for it once receipt has ended.
        (report_no_snap_receipt_from_july, None, 3, [f"{YEAR}-12"]),
        (report_no_snap_receipt_until_june, None, 3, []),
    ],
)
def test_reported_receipt_a_reform_changes_is_read_in_december_only(
    reform, receipt, months, stored
):
    simulation = simulation_with(
        reform, puerto_rico_and_georgia_since_2024(SNAP_FROM_OCTOBER, receipt)
    )
    head_start = simulation.calculate("head_start", YEAR)
    assert head_start[1] == 0
    assert head_start[4] == pytest.approx(12_826.99 * months / 12, abs=0.01)
    for variable in ["school_meal_net_subsidy", "reduced_price_school_meals"]:
        simulation.calculate(variable, YEAR)
    assert known_periods(simulation, "receives_snap") == stored


def test_a_receipt_formula_from_the_next_year_leaves_the_months():
    # Before the formula starts, receipt stays an input that calculates
    # nothing, so the months read it in every month, as without the reform.
    reformed = simulation_with(
        report_snap_receipt_from_the_next_year,
        receipt_family(receives_snap=REPORTED_FROM_OCTOBER),
    )
    baseline = Simulation(situation=receipt_family(receives_snap=REPORTED_FROM_OCTOBER))
    assert reformed.calculate("head_start_qualifying_months", YEAR)[1] == 3
    for variable in [
        "head_start_qualifying_months",
        "head_start",
        "school_meal_categorical_eligibility_months",
        "school_meal_net_subsidy",
    ]:
        np.testing.assert_allclose(
            reformed.calculate(variable, YEAR), baseline.calculate(variable, YEAR)
        )


def test_snap_a_reform_makes_a_stock_is_read_for_the_year():
    # Core reads a stock for a year as its last month, so main reads only
    # December's SNAP, which each family supplies. The Georgia family's SNAP
    # in December covers the year.
    simulation = simulation_with(
        make_snap_a_stock, puerto_rico_and_georgia_since_2024({f"{YEAR}-12": 100})
    )
    head_start = simulation.calculate("head_start", YEAR)
    assert head_start[1] == 0
    assert head_start[4] == pytest.approx(12_826.99, abs=0.01)
    np.testing.assert_allclose(
        simulation.calculate("school_meal_daily_subsidy", YEAR), [0.81, 6.80]
    )
    assert known_periods(simulation, "snap") == [f"{YEAR}-12"]


LIST_VALUED_PARAMETER = (
    "gov.states.ak.dol.unemployment_insurance.duration.ratio_thresholds"
)


class add_a_list_valued_parameter_route(Reform):
    """Adds a parameter whose value is a list of five numbers to the school
    meal program list. Core adds the list to the programs' sum element by
    element, so the reform applies to a simulation of five households."""

    def apply(self):
        def add_route(parameters):
            p = parameters.gov.usda.school_meals
            programs = p.categorical_eligibility("2025-01-01")
            p.categorical_eligibility.update(
                start=instant("2025-01-01"),
                stop=instant("2100-12-31"),
                value=[*programs, LIST_VALUED_PARAMETER],
            )
            return parameters

        self.modify_parameters(add_route)


def test_a_list_valued_parameter_in_the_program_list_covers_the_year():
    # Each of the parameter's five values exceeds zero, so each household's
    # categorical eligibility covers the year, not the months from its
    # October SNAP.
    situation = {"people": {}, "spm_units": {}, "households": {}}
    for index in range(5):
        single = school_child(3)
        child = f"child_{index}"
        situation["people"][child] = single["people"]["child"]
        for group, name in [("spm_units", "spm_unit"), ("households", "household")]:
            entity = single[group][name]
            entity["members"] = [child]
            situation[group][f"{name}_{index}"] = entity
    simulation = simulation_with(add_a_list_valued_parameter_route, situation)
    np.testing.assert_array_equal(
        simulation.calculate("school_meal_categorical_eligibility_months", YEAR),
        [12] * 5,
    )


def test_head_start_calculates_no_early_head_start_eligibility():
    # Head Start needs neither Early Head Start eligibility nor, with these
    # supplied values, SNAP. Each four-year-old gets its state's full year.
    simulation = reformed_simulation(
        read_snap_now_and_change_more_from_2026,
        puerto_rico_and_georgia_with_supplied_values(),
    )
    p = system.parameters(f"{YEAR}-01-01").gov.hhs.head_start
    per_child = [p.spending[state] / p.enrollment[state] for state in ["PR", "GA"]]
    np.testing.assert_allclose(
        simulation.calculate("head_start", YEAR),
        [0, per_child[0], 0, 0, per_child[1], 0],
        rtol=1e-6,
    )


def test_supplied_meal_values_calculate_no_daily_subsidy():
    # A supplied tier and net subsidy give the free meals without the daily
    # subsidy, so a reformed daily subsidy that reads SNAP stays uncalculated.
    simulation = reformed_simulation(
        read_snap_now_and_change_more_from_2026,
        puerto_rico_and_georgia_with_supplied_values(),
    )
    np.testing.assert_allclose(
        simulation.calculate("free_school_meals", YEAR), [1_000, 1_000]
    )
    np.testing.assert_array_equal(
        simulation.calculate("reduced_price_school_meals", YEAR), [0, 0]
    )
