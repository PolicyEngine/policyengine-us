"""A college savings total set after the situation was built counts."""

import numpy as np

from policyengine_us import Simulation


def _simulation():
    return Simulation(
        situation={
            "people": {"filer": {"age": {"2026": 35}}, "other": {"age": {"2026": 40}}},
            "tax_units": {
                "one": {"members": ["filer"]},
                "two": {"members": ["other"]},
            },
            "households": {
                "home": {"members": ["filer"], "state_code": {"2026": "CO"}},
                "next": {"members": ["other"], "state_code": {"2026": "CO"}},
            },
        }
    )


def test_a_total_set_later_counts_for_every_return():
    simulation = _simulation()
    simulation.set_input("investment_in_529_plan", 2026, np.array([17_500.0, 0.0]))
    result = simulation.calculate("co_collegeinvest_subtraction", 2026)
    np.testing.assert_allclose(result, [17_500, 0])


def test_without_a_total_the_payments_count():
    simulation = _simulation()
    simulation.set_input(
        "investment_in_529_plan_indv", 2026, np.array([9_000.0, 30_000.0])
    )
    result = simulation.calculate("co_collegeinvest_subtraction", 2026)
    np.testing.assert_allclose(result, [9_000, 26_200])
