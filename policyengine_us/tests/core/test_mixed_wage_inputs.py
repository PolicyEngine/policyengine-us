"""Wages entered through two different fields in one simulation."""

import numpy as np

from policyengine_us import Simulation


def test_varying_one_households_wages_keeps_the_other_households_wages():
    simulation = Simulation(
        situation={
            "people": {
                "parent1": {"age": 35, "employment_income_before_lsr": 14_208},
                "child1": {"age": 8},
                "child2": {"age": 4},
                "parent2": {"age": 30},
                "child3": {"age": 5},
            },
            "tax_units": {
                "tax_unit1": {"members": ["parent1", "child1", "child2"]},
                "tax_unit2": {"members": ["parent2", "child3"]},
            },
            "spm_units": {
                "spm_unit1": {
                    "members": ["parent1", "child1", "child2"],
                    "is_tanf_enrolled": True,
                },
                "spm_unit2": {
                    "members": ["parent2", "child3"],
                    "is_tanf_enrolled": True,
                },
            },
            "households": {
                "household1": {
                    "members": ["parent1", "child1", "child2"],
                    "state_code": "MI",
                },
                "household2": {
                    "members": ["parent2", "child3"],
                    "state_code": "MI",
                },
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": 2025,
                        "index": 3,  # parent2
                        "min": 0,
                        "max": 6_000,
                        "count": 2,
                    }
                ]
            ],
        },
        default_input_period=2025,
    )

    benefits = simulation.calculate("mi_fip", "2025-01").reshape(2, 2)

    # The first household keeps its $1,184 a month, so it gets $583 - $492 = $91.
    # The second gets $478 with no wages and $478 - $150 = $328 with $500 a month.
    np.testing.assert_allclose(benefits, [[91, 478], [91, 328]], atol=0.01)
