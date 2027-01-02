from policyengine_us import Simulation


def test_adding_atap_receipt_history_recalculates_countable_income():
    simulation = Simulation(
        situation={
            "people": {
                "adult": {"employment_income_before_lsr": {"2025": 9600, "2026": 9600}},
                "child": {"age": {"2026": 8}},
            },
            "spm_units": {
                "unit": {
                    "members": ["adult", "child"],
                    "is_tanf_enrolled": {"2026-01": True},
                }
            },
            "households": {
                "home": {
                    "members": ["adult", "child"],
                    "state_code": {"2025": "AK", "2026": "AK"},
                }
            },
        }
    )
    variable = "ak_atap_countable_earned_income_person"
    assert simulation.calculate(variable, "2026-01").tolist() == [435.5, 0]
    assert simulation.calculate("ak_atap_countable_income", "2026-01").tolist() == [
        435.5
    ]

    for month in range(1, 13):
        simulation.set_input("receives_tanf", f"2025-{month:02}", [True])

    # ($800 - $150) * 75% = $487.50 after twelve qualifying earnings months.
    assert simulation.calculate(variable, "2026-01").tolist() == [487.5, 0]
    assert simulation.calculate("ak_atap_countable_income", "2026-01").tolist() == [
        487.5
    ]
