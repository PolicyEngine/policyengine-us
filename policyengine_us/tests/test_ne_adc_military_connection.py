import numpy as np

from policyengine_us import Simulation


def test_ne_adc_military_connection_without_situation_rows():
    resident = "LEGAL_PERMANENT_RESIDENT"
    simulation = Simulation(
        situation={
            "people": {
                "soldier": {
                    "age": {2025: 28, 2026: 29},
                    "immigration_status": {2025: resident, 2026: resident},
                    "years_since_us_entry": {2025: 1, 2026: 2},
                    "is_military": {2025: True, 2026: True},
                }
            },
            "households": {
                "home": {
                    "members": ["soldier"],
                    "state_code": {2025: "NE", 2026: "NE"},
                }
            },
        }
    )
    simulation.set_input("is_snap_alien_military_connected", 2025, np.array([False]))

    # Both years fall short of 5 years and 40 quarters. The 2025 denial
    # controls that year alone, so active duty waives the wait in 2026.
    variable = "ne_adc_immigration_status_eligible"
    np.testing.assert_array_equal(simulation.calculate(variable, 2025), [False])

    simulation.situation_input = None
    simulation._ltss_builder_input = None
    np.testing.assert_array_equal(simulation.calculate(variable, 2026), [True])
