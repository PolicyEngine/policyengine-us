"""The monthly premiums behind the credit add up to an entered yearly total."""

import numpy as np
import pytest
from policyengine_core.periods import period

from policyengine_us import Simulation
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_selected_plan_premium,
)

MONTHS = [f"2025-{month:02}" for month in range(1, 13)]


@pytest.mark.parametrize("total", [7_199.92, 7_200, 7_200.08])
def test_blank_medicaid_months_take_no_part_of_the_yearly_total(total):
    # A Texas parent has Medicaid from January through April 2025, leaves those
    # months blank and pays 900 a month from May: 8 x 900 = 7,200. A total eight
    # cents lower or higher moves each paid month by a cent, and none goes to
    # the blank months.
    members = ["parent", "younger", "older"]
    simulation = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {"2025": 39},
                    "employment_income": {"2025": 33_000},
                    "medicaid_transitional_coverage_months": {"2025": 4},
                },
                "younger": {"age": {"2025": 4}},
                "older": {"age": {"2025": 10}},
            },
            "tax_units": {
                "family": {
                    "members": members,
                    "slcsp": {month: 900 for month in MONTHS},
                    "monthly_selected_marketplace_plan_premium_proxy": {
                        month: 900 for month in MONTHS[4:]
                    },
                    "selected_marketplace_plan_premium_proxy": {"2025": total},
                }
            },
            "households": {"home": {"members": members, "state_code": {"2025": "TX"}}},
        }
    )
    premiums = coverage_family_selected_plan_premium(
        simulation.populations["tax_unit"],
        period("2025"),
        simulation.tax_benefit_system.parameters,
        monthly=True,
    )
    assert [str(month) for month in premiums] == MONTHS[4:]
    # An eighth of the total for each month: 899.99, 900 and 900.01.
    np.testing.assert_allclose(
        [amount[0] for amount in premiums.values()], total / 8, atol=0.002
    )
