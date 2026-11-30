from policyengine_us import Simulation


def test_montana_wage_override_invalidates_branch_exemption():
    year = 2026
    simulation = Simulation(
        situation={
            "people": {
                "retiree": {
                    "age": {year: 45},
                    "military_retirement_pay": {year: 30_000},
                    "employment_income": {year: 50_000},
                },
            },
            "households": {
                "home": {"members": ["retiree"], "state_name": {year: "MT"}},
            },
        }
    )
    branch = simulation.get_branch("wage_override")
    exemption = "mt_military_retirement_exemption"
    assert branch.calculate(exemption, year).tolist() == [15_000]

    branch.set_input(
        "mt_military_retirement_montana_source_wage_income_override", year, [0]
    )

    assert branch.calculate(exemption, year).tolist() == [0]
