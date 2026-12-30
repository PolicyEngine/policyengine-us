"""Marketplace cost-sharing tiers when a total is entered or a reform changes it.

csr_income adds household income again from its entries, in cents. That is the
household's income only while the model works out every amount between the
entries and aca_magi. If one of them is entered, the comparison keeps the
aca_magi that the model stores.

The first test follows the formulas down from aca_magi with Core's tracer. It
enters each yearly amount that it finds, one at a time, a few cents to a few
dollars away from the amount that the model works out, and compares the tier
with the stored aca_magi. The families sit four cents from 250 percent of the
poverty line, more than 32-bit addition can move a total. An amount that
csr_income passes over therefore shows up as a wrong tier.

Why Python: the YAML cases enter one named total each. This finds the totals
in the formulas, so a new one between the entries and aca_magi fails here
until _income.py knows it.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.model_api import YEAR, Person, Variable
from policyengine_us.variables.gov.aca.csr._income import TOTALS

PERIOD = 2026
# Three people under the 2025 guidelines: $26,650 x 2.5.
LIMIT = 66_625
OFFSETS = [-0.04, 0.04]
STEPS = [sign * step for step in (0.09, 0.17, 1.2, 6) for sign in (-1, 1)]
MEMBERS = 3
ENROLLED = [
    "person_receives_aca",
    "pays_aca_premium",
    "is_aca_marketplace_enrollee",
    "is_aca_ptc_eligible",
    "is_aca_ptc_eligible_before_premium",
]

# Head, spouse and a child who must file. The head's wages are set so that the
# family lands beside the limit.
FAMILIES = [
    {
        "other_net_gain": 600,
        "people": [
            {
                "traditional_401k_contributions": 1_000,
                "pre_tax_health_insurance_premiums": 500,
                "taxable_public_pension_income": 5_000,
                "taxable_private_pension_income": 6_000,
                "qualified_dividend_income": 300,
                "non_qualified_dividend_income": 200,
                "long_term_capital_gains": 900,
                "taxable_interest_income": 100,
                "tax_exempt_interest_income": 50,
                "early_withdrawal_penalty": 40,
                "disability_benefits": 2_000,
                "tax_exempt_disability_benefits": 500,
            },
            {
                "short_term_capital_gains": -2_500,
                "rental_income": -1_200,
                "social_security_retirement": 3_000,
            },
            {
                "employment_income": 20_000,
                "taxable_interest_income": 100,
                "early_withdrawal_penalty": 20,
                "short_term_capital_gains": -300,
                "social_security_survivors": 1_000,
            },
        ],
    },
    {
        "other_net_gain": -400,
        "people": [
            {"self_employment_income": 20_000, "partnership_income": 1_500},
            {
                "self_employment_income": 9_000,
                "farm_operations_income": -700,
                "long_term_capital_gains": -3_500,
            },
            {"self_employment_income": 18_000, "rental_income": -250},
        ],
    },
]
COPIES = [
    (family, offset, step, target)
    for family in range(len(FAMILIES))
    for offset in OFFSETS
    for step in STEPS
    for target in range(MEMBERS)
]


def simulate(head_wages):
    """One copy of a family for each offset, step and family member."""
    people, tax_units, households = {}, {}, {}
    marital_units, families, spm_units = {}, {}, {}
    for index, (family, _, _, _) in enumerate(COPIES):
        members = [f"{role}_{index}" for role in ("head", "spouse", "child")]
        entries = FAMILIES[family]["people"]
        for person, age, own in zip(members, (63, 63, 17), entries):
            people[person] = {
                "age": {PERIOD: age},
                **{name: {PERIOD: amount} for name, amount in own.items()},
                **{name: {PERIOD: True} for name in ENROLLED},
            }
        people[members[0]]["employment_income"] = {PERIOD: head_wages[index]}
        people[members[0]]["is_tax_unit_head"] = {PERIOD: True}
        people[members[1]]["is_tax_unit_spouse"] = {PERIOD: True}
        people[members[2]]["is_tax_unit_dependent"] = {PERIOD: True}
        tax_units[f"tax_unit_{index}"] = {
            "members": members,
            "filing_status": {PERIOD: "JOINT"},
            "selected_marketplace_plan_category": {PERIOD: "SILVER"},
            "other_net_gain": {PERIOD: FAMILIES[family]["other_net_gain"]},
        }
        households[f"household_{index}"] = {
            "members": members,
            "state_code": {PERIOD: "TX"},
        }
        marital_units[f"couple_{index}"] = {"members": members[:2]}
        marital_units[f"child_{index}"] = {"members": members[2:]}
        families[f"family_{index}"] = {"members": members}
        spm_units[f"spm_unit_{index}"] = {"members": members}
    return Simulation(
        situation={
            "people": people,
            "tax_units": tax_units,
            "households": households,
            "marital_units": marital_units,
            "families": families,
            "spm_units": spm_units,
        }
    )


def values(simulation, name):
    return np.asarray(simulation.calculate(name, PERIOD), dtype=float)


def tiers(simulation):
    category = simulation.calculate("marketplace_csr_category", PERIOD)
    return np.asarray(category.decode_to_str()) == "AV_73"


def names_below(node):
    for child in node.children:
        yield child.name
        yield from names_below(child)


@pytest.fixture(scope="module")
def wages():
    offsets = np.array([offset for _, offset, _, _ in COPIES])
    start = np.full(len(COPIES), 10_000.0)
    away = LIMIT + offsets - values(simulate(start), "aca_magi")
    return np.round(start + away, 2)


@pytest.fixture(scope="module")
def worked_out(wages):
    """The yearly amounts that the model works out below aca_magi."""
    simulation = simulate(wages)
    simulation.trace = True
    income = values(simulation, "aca_magi")
    offsets = np.array([offset for _, offset, _, _ in COPIES])
    np.testing.assert_allclose(income, LIMIT + offsets, atol=0.02)
    (root,) = [tree for tree in simulation.tracer.trees if tree.name == "aca_magi"]
    system = simulation.tax_benefit_system
    found = {}
    for name in sorted(set(names_below(root))):
        variable = system.get_variable(name)
        is_amount = variable.value_type is float and variable.definition_period == YEAR
        if (
            is_amount
            and variable.entity.key in ("person", "tax_unit")
            and not simulation.get_holder(name).get_input_periods("default")
        ):
            found[name] = np.round(values(simulation, name), 2)
    return found


def test_the_formulas_below_aca_magi_read_every_total(worked_out):
    assert set(TOTALS) <= set(worked_out)


def test_an_entered_amount_keeps_the_tier_of_the_stored_income(wages, worked_out):
    steps = np.array([step for _, _, step, _ in COPIES])
    target = np.array([target for _, _, _, target in COPIES])
    before = LIMIT + np.array([offset for _, offset, _, _ in COPIES])
    wrong, unmoved = [], []
    # Each branch enters one amount and calculates the rest for itself.
    entries = simulate(wages)
    for name, amount in worked_out.items():
        entered = amount.copy()
        if len(entered) == len(COPIES):
            entered += steps
        else:
            entered[np.arange(len(COPIES)) * MEMBERS + target] += steps
        # Benefits, taxes and deductions are never negative.
        entered = np.where(amount >= 0, np.maximum(entered, 0), entered)
        simulation = entries.get_branch(name)
        simulation.set_input(name, PERIOD, entered)
        income = np.round(values(simulation, "aca_magi"), 2)
        clear = np.abs(income - LIMIT) > 0.02
        if (tiers(simulation) != (income <= LIMIT))[clear].any():
            wrong.append(name)
        if name in TOTALS and np.abs(income - before).max() < 0.05:
            unmoved.append(name)
    assert not wrong
    # Each total that _income.py names moves household income.
    assert not unmoved


class irs_gross_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR

    def formula(person, period, parameters):
        return person("employment_income", period) + 0.09


class nine_cents_more(Reform):
    def apply(self):
        self.update_variable(irs_gross_income)


# Basic income that counts for tax isn't one of the sources of gross income.
taxed_basic_income = Reform.from_dict(
    {
        "gov.contrib.ubi_center.basic_income.taxable": {"2026-01-01.2026-12-31": True},
        "gov.contrib.ubi_center.basic_income.amount.person.flat": {
            "2026-01-01.2026-12-31": 0.09
        },
    },
    country_id="us",
)


@pytest.mark.parametrize(
    "reform, category",
    [
        (None, "AV_73"),
        (nine_cents_more, "NONE"),
        (taxed_basic_income, "NONE"),
    ],
)
def test_a_changed_formula_keeps_the_tier_of_the_stored_income(reform, category):
    # $15,650 x 2.5 = $39,125.
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {PERIOD: 40},
                    "employment_income": {PERIOD: 39_125},
                    **{name: {PERIOD: True} for name in ENROLLED},
                }
            },
            "tax_units": {
                "tax_unit": {
                    "members": ["adult"],
                    "selected_marketplace_plan_category": {PERIOD: "SILVER"},
                }
            },
            "households": {
                "household": {"members": ["adult"], "state_code": {PERIOD: "TX"}}
            },
        },
        reform=reform,
    )
    result = simulation.calculate("marketplace_csr_category", PERIOD)
    assert result.decode_to_str().tolist() == [category]
