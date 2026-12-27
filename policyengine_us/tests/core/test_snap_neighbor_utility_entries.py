"""Kentucky SNAP: one household's entries on heating don't speak for its neighbor."""

# A YAML case doesn't keep who entered what, so it can't see a missing entry beside a
# neighbor's. Simulation(situation=...) does.
from policyengine_us import Simulation

YEAR = "2026"


def test_neighbors_heating_entries_do_not_answer_for_a_propane_bill():
    # Each renter of 70 has Social Security of 1,120 a month and rent of 219.50.
    # The first pays 651 a month for propane and says that it heats, but enters
    # neither flag. Its bill doesn't count: 9 x 24 + 3 x 35 = 321.
    # The second pays 651 a month for electricity and enters both flags as false. Its
    # bill counts: 9 x 149 + 3 x 160 = 1,821.
    utilities = {
        "first": {
            "bottled_gas_expense": {YEAR: 7_812},
            "heating_type": {YEAR: "PROPANE"},
        },
        "second": {
            "pre_subsidy_electricity_expense": {YEAR: 7_812},
            "has_heating_expense": {YEAR: False},
            "has_cooling_expense": {YEAR: False},
        },
    }
    situation = {
        "people": {
            name: {
                "age": {YEAR: 70},
                "social_security_retirement": {YEAR: 13_440},
                "weekly_hours_worked_before_lsr": {YEAR: 0},
                "rent": {YEAR: 2_634},
            }
            for name in utilities
        },
        "spm_units": {
            name: {
                "members": [name],
                "has_snap_qualifying_energy_assistance": {YEAR: False},
                **bills,
            }
            for name, bills in utilities.items()
        },
        "households": {
            name: {"members": [name], "state_code": {YEAR: "KY"}} for name in utilities
        },
    }
    for entity in ("tax_units", "families", "marital_units"):
        situation[entity] = {name: {"members": [name]} for name in utilities}
    simulation = Simulation(situation=situation)
    assert simulation.calculate("snap", 2026).round(2).tolist() == [321, 1_821]
