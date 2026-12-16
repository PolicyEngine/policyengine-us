"""Wages and other inputs entered through two different fields."""

import numpy as np
import pytest
from policyengine_core.errors import SituationParsingError

from policyengine_us import Simulation
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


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


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
def test_each_person_keeps_the_amount_entered(public, pre_response):
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {"2026": 40}, public: {"2026": 30}},
                "partner": {"age": {"2026": 40}, pre_response: {"2026": 20}},
            }
        }
    )

    for name in (public, pre_response):
        assert simulation.calculate(name, 2026).tolist() == [30, 20]


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("entry", [{"2026": "many"}, {"ETERNITY": 30}])
def test_an_error_names_the_input_that_was_entered(public, pre_response, entry):
    with pytest.raises(SituationParsingError) as error:
        Simulation(
            situation={"people": {"parent": {"age": {"2026": 40}, public: entry}}}
        )

    assert public in str(error.value)
    assert pre_response not in str(error.value)
