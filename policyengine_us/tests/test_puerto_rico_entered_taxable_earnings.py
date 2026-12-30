"""Taxable earnings count however a Puerto Rico family enters them.

26 U.S.C. 24(d)(1)(B)(i) counts taxable earnings, and 26 U.S.C. 933(1) keeps pay
from the US government taxable. The YAML cases enter actc_earned_income, line 18a
of Schedule 8812, with the household. Here it follows as an array.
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
