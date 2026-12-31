import numpy as np
from policyengine_us import Simulation


def test_an_array_set_after_the_situation_keeps_its_answers():
    parent = {
        "age": {"2025": 19},
        "is_in_foster_care": {"2025": True},
        "own_children_in_household": {"2025": 1},
    }
    simulation = Simulation(
        situation={
            "people": {"first": parent, "second": dict(parent)},
            "households": {
                "one": {"members": ["first"], "state_code": {"2025": "CA"}},
                "two": {"members": ["second"], "state_code": {"2025": "CA"}},
            },
        }
    )
    simulation.set_input(
        "ca_foster_care_minor_dependent", "2025-01", np.array([True, False])
    )
    eligible = simulation.calculate(
        "ca_la_infant_supplement_eligible_person", "2025-01"
    )
    assert eligible.tolist() == [True, False]
