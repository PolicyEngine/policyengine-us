"""An array of countable income set after the situation is every family's answer."""

from policyengine_us import Simulation


def test_an_array_of_countable_income_answers_for_every_family():
    people, homes = {}, {}
    for name in ("at_the_limit", "above_it", "no_income"):
        people[f"{name}_parent"] = {
            "age": {"2026": 35},
            "employment_income": {"2026": 60_000},
        }
        people[f"{name}_child"] = {"age": {"2026": 4}}
        homes[name] = {"members": [f"{name}_parent", f"{name}_child"]}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": homes,
            "spm_units": homes,
            "families": homes,
            "households": {
                name: {**home, "state_code": {"2026": "WV"}}
                for name, home in homes.items()
            },
        }
    )
    simulation.set_input("wv_ccap_countable_income", "2026-01", [3_151, 3_151.01, 0])
    # Appendix A's intake limit for two people is $3,151 a month. The wages of
    # $60,000 / 12 = $5,000 would fail each family.
    eligible = simulation.calculate("wv_ccap_income_eligible", "2026-01")
    assert eligible.tolist() == [True, False, True]
