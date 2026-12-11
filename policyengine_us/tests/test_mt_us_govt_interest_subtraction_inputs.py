import pytest

from policyengine_us import Simulation


def test_first_agi_input_updates_cached_montana_interest_subtraction():
    year = 2024
    subtraction = "mt_us_govt_interest_subtraction"
    simulation = Simulation(
        situation={
            "people": {
                "filer": {
                    "age": {year: 40},
                    "employment_income": {year: 50_000},
                    "us_govt_interest_person": {year: 1_000},
                }
            },
            "households": {"home": {"members": ["filer"], "state_code": {year: "MT"}}},
        }
    )
    # Computed AGI includes wages alone, so Schedule I line 11 is zero.
    assert simulation.calculate(subtraction, year).item() == 0
    branch = simulation.get_branch("first_agi_input")
    assert branch.calculate(subtraction, year).item() == 0
    branch.set_input("adjusted_gross_income", year, [51_000])

    # AGI includes 1,000 of Treasury interest, so Schedule I line 11 is 1,000.
    # Montana taxable income = 51,000 - 14,600 - 1,000 = 35,400.
    # Montana tax = 35,400 x 5.9% - 246 = 1,842.60.
    actual = tuple(
        branch.calculate(variable, year).item()
        for variable in (subtraction, "mt_taxable_income", "mt_income_tax")
    )
    assert actual == pytest.approx((1_000, 35_400, 1_842.60), abs=0.01, rel=0)
    assert simulation.calculate(subtraction, year).item() == 0
