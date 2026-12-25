from policyengine_us import Simulation


def test_vehicle_debt_override_is_local_to_branch():
    # YAML cannot create a branch after caching the parent's estimate.
    parent = Simulation(
        situation={
            "people": {"adult": {"age": {2026: 35}}},
            "households": {
                "home": {
                    "members": ["adult"],
                    "state_code": {2026: "TN"},
                    "household_vehicles_value": {2026: 9000},
                    "household_vehicles_debt": {2026: 1000},
                }
            },
        }
    )
    variable = "tn_ff_countable_resources"
    # 9,000 - 1,000 - 4,600 = 3,400 before the debt changes.
    assert parent.calculate(variable, "2026-01").item() == 3400
    branch = parent.get_branch("reported_debt")
    branch.set_input("household_vehicles_debt", 2026, [9000])
    assert branch.calculate(variable, "2026-01").item() == 0
    assert parent.calculate(variable, "2026-01").item() == 3400
