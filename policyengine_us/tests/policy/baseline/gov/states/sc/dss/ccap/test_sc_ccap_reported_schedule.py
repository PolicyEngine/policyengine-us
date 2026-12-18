from policyengine_us import Simulation


def test_omitted_hours_differ_from_reported_zero():
    # The household constructor preserves which people supplied a value.
    # The Core YAML runner supplies a single input array for the population.
    simulation = Simulation(
        situation={
            "people": {
                "reported": {
                    "childcare_hours_per_week": {"2025": 0},
                    "childcare_days_per_week": {"2025": 5},
                },
                "omitted": {"childcare_days_per_week": {"2025": 5}},
                "derived": {
                    "childcare_hours_per_day": {"2025": 3},
                    "childcare_days_per_week": {"2025": 5},
                },
            },
            "households": {
                "home": {
                    "members": ["reported", "omitted", "derived"],
                    "state_code": {"2025": "SC"},
                }
            },
        }
    )
    # 0 < 15, omitted hours retain the attendance fallback, and 3 * 5 = 15.
    assert simulation.calculate(
        "sc_ccap_meets_minimum_care_hours", "2025-11"
    ).tolist() == [False, True, True]
