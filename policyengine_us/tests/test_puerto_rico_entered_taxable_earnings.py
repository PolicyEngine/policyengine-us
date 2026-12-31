"""Taxable earnings count however a Puerto Rico family enters them.

26 U.S.C. 24(d)(1)(B)(i) counts taxable earnings, and 26 U.S.C. 933(1) keeps pay
from the US government taxable. The YAML cases enter actc_earned_income, line 18a
of Schedule 8812, with the household. Here entries follow as arrays.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

YEAR = 2025


@pytest.mark.parametrize("entry", [[12_000, 0], [0, 12_000]])
def test_taxable_earnings_set_after_the_household_is_built(entry):
    situation = {"people": {}, "tax_units": {}, "households": {}}
    for i in range(2):
        parent, child = members = [f"parent_{i}", f"child_{i}"]
        situation["people"][parent] = {
            "age": {YEAR: 40},
            "employment_income": {YEAR: 12_000},
        }
        situation["people"][child] = {"age": {YEAR: 8}}
        situation["tax_units"][f"unit_{i}"] = {
            "members": members,
            "puerto_rico_income": {YEAR: 0},
        }
        situation["households"][f"home_{i}"] = {
            "members": members,
            "state_code": {YEAR: "PR"},
        }
    simulation = Simulation(situation=situation)
    simulation.set_input("actc_earned_income", YEAR, np.array(entry))
    # Federal pay: 15% x ($12,000 - $2,500) = $1,425.
    # Local pay: payroll tax of 7.65% x $12,000 = $918.
    expected = [1_425 if amount else 918 for amount in entry]
    refund = simulation.calculate("refundable_ctc", YEAR)
    np.testing.assert_allclose(refund, expected, atol=0.01)


def simulate(*homes):
    """Build a home for each state, list of people and list of unit entries."""
    situation = {"people": {}, "tax_units": {}, "households": {}}
    for i, (state, people, entries) in enumerate(homes):
        members = [f"person_{i}_{j}" for j in range(len(people))]
        for member, person in zip(members, people):
            situation["people"][member] = {k: {YEAR: v} for k, v in person.items()}
        situation["tax_units"][f"unit_{i}"] = {
            "members": members,
            **{k: {YEAR: v} for k, v in entries.items()},
        }
        situation["households"][f"home_{i}"] = {
            "members": members,
            "state_code": {YEAR: state},
        }
    return Simulation(situation=situation)


ADULT, CHILD = {"age": 40}, {"age": 8}


@pytest.mark.parametrize("order", [1, -1])
def test_irs_wages_set_after_the_household_is_built(order):
    # $5,000 of the first family's $45,000 went into a pension plan.
    saver = {**ADULT, "employment_income": 45_000, "irs_gross_income": 40_000}
    mixed = {**ADULT, "employment_income": 65_000, "irs_gross_income": 65_000}
    homes = [
        ("PR", [saver, ADULT, CHILD], {"actc_earned_income": 40_000}),
        ("PR", [mixed, CHILD, CHILD], {"actc_earned_income": 5_000}),
    ]
    wages = [[40_000, 0, 0], [0, 0, 0]]
    simulation = simulate(*homes[::order])
    simulation.set_input("irs_employment_income", YEAR, np.concatenate(wages[::order]))
    # Line 18a covers all pay of the first family: $2,200 less federal tax of
    # 10% x ($40,000 - $31,500) = $850. The second has $60,000 of local pay, so
    # payroll tax of 7.65% x $65,000 = $4,972.50 stops at 2 x $1,700.
    refund = simulation.calculate("pr_refundable_ctc", YEAR)
    np.testing.assert_allclose(refund, [1_350, 3_400][::order], atol=0.01)


@pytest.mark.parametrize("order", [1, -1])
def test_earned_income_set_after_the_household_is_built(order):
    landlord = {**ADULT, "rental_income": 10_000}
    worker = {**ADULT, "employment_income": 12_000}
    homes = [
        ("PR", [landlord, CHILD, CHILD], {"puerto_rico_income": 10_000}),
        ("PR", [ADULT, CHILD, CHILD], {}),
        ("PR", [worker, CHILD], {}),
    ]
    simulation = simulate(*homes[::order])
    earned = np.array([20_000, 20_000, 0][::order])
    simulation.set_input("eitc_earned_income", YEAR, earned)
    # 15% x ($20,000 - $2,500) = $2,625, beside exempt rent or with a blank entry.
    # Local pay is exempt, so payroll tax counts: 7.65% x $12,000 = $918.
    refund = simulation.calculate("refundable_ctc", YEAR)
    np.testing.assert_allclose(refund, [2_625, 2_625, 918][::order], atol=0.01)


@pytest.mark.parametrize("order", [1, -1])
def test_a_puerto_rico_family_leaves_refunds_elsewhere_alone(order):
    # 15% x ($5,000.90 - $2,500) = $375.135, which rounds either way.
    texas = ("TX", [{**ADULT, "employment_income": 5_000.90}, CHILD], {})
    federal = {**ADULT, "employment_income": 20_000, "taxable_interest_income": 5}
    puerto_rico = ("PR", [federal, CHILD], {"puerto_rico_income": 5})
    alone = simulate(texas).calculate("refundable_ctc", YEAR)
    both = simulate(*[texas, puerto_rico][::order]).calculate("refundable_ctc", YEAR)
    assert both[::order][0] == alone[0]
