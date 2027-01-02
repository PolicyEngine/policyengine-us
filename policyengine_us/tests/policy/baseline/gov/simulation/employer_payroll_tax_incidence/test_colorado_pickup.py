"""A reform simulation with a current-law baseline is unavailable in YAML."""

import numpy as np
from policyengine_core.reforms import Reform

from policyengine_us import Simulation


def test_colorado_tipped_workers_with_and_without_employer_pickup():
    reform = Reform.from_dict(
        {
            "gov.contrib.tax_exempt.in_effect": {"2025-01-01.2026-12-31": True},
            "gov.contrib.tax_exempt.tip_income.payroll_tax_exempt": {
                "2025-01-01.2026-12-31": True
            },
        },
        country_id="us",
    )
    years = ("2025", "2026")
    shares = {"full": 0, "none": 1, "half": 0.5}
    people = {
        name: {
            "age": {year: 35 for year in years},
            "employment_income_before_lsr": {year: 100_000 for year in years},
            "tip_income": {year: 10_000 for year in years},
            "state_payroll_premium_deduction_share": {year: share for year in years},
        }
        for name, share in shares.items()
    }
    households = {
        name: {"members": [name], "state_code": {year: "CO" for year in years}}
        for name in people
    }
    simulation = Simulation(
        situation={"people": people, "households": households}, reform=reform
    )
    # FUTA is capped. The 10,000 x 7.65% saving funds a raise and FICA.
    # From 2026 the employer also pays 0.44% x (1 - share) on the raise
    # and FICA on that premium. Divide 765 by 1.0765 and by 1 + that rate.
    change = "employer_payroll_tax_fixed_employer_cost_change"
    np.testing.assert_allclose(
        simulation.calculate(change, "2025"), [710.6363] * 3, atol=0.0001, rtol=0
    )
    np.testing.assert_allclose(
        simulation.calculate(change, "2026"),
        [707.5232, 710.6363, 709.0764],
        atol=0.0001,
        rtol=0,
    )
