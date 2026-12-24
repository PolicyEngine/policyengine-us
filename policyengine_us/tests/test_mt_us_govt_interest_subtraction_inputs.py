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


def _montana_return(*, agi=None, **components):
    year = 2024
    tax_unit = {"members": ["filer"]}
    if agi is not None:
        tax_unit["adjusted_gross_income"] = {year: agi}
    return Simulation(
        situation={
            "people": {
                "filer": {
                    "age": {year: 40},
                    "employment_income": {year: 50_000},
                    "us_govt_interest_person": {year: 1_000},
                    **{name: {year: amount} for name, amount in components.items()},
                }
            },
            "tax_units": {"return": tax_unit},
            "households": {"home": {"members": ["filer"], "state_code": {year: "MT"}}},
        }
    )


def _check_montana_outputs(simulation, expected):
    actual = tuple(
        simulation.calculate(variable, 2024).item()
        for variable in (
            "mt_us_govt_interest_subtraction",
            "mt_taxable_income",
            "mt_income_tax",
        )
    )
    assert actual == pytest.approx(expected, abs=0.01, rel=0)


def test_agi_override_keeps_inherited_components_and_updates_cached_tax():
    parent = _montana_return(taxable_interest_income=400, dividend_income=0)
    # Line 11 = min(1,000, 400 + 0) = 400. AGI = 50,000 + 400 = 50,400.
    # 50,400 - 14,600 - 400 = 35,400. Tax = 35,400 x 5.9% - 246 = 1,842.60.
    initial = (400, 35_400, 1_842.60)
    _check_montana_outputs(parent, initial)
    child = parent.get_branch("override_agi")
    sibling = parent.get_branch("sibling")
    _check_montana_outputs(child, initial)
    child.set_input("adjusted_gross_income", 2024, [51_000])

    # 51,000 - 14,600 - 400 = 36,000. Tax = 36,000 x 5.9% - 246 = 1,878.
    _check_montana_outputs(child, (400, 36_000, 1_878.00))
    _check_montana_outputs(parent, initial)
    _check_montana_outputs(sibling, initial)


def test_component_inputs_replace_cached_supplied_agi_fallback():
    parent = _montana_return(agi=50_400)
    # Line 11 starts at 1,000. Taxable income = 50,400 - 14,600 - 1,000 = 34,800.
    # Tax = 34,800 x 5.9% - 246 = 1,807.20.
    initial = (1_000, 34_800, 1_807.20)
    _check_montana_outputs(parent, initial)
    child = parent.get_branch("add_components")
    sibling = parent.get_branch("sibling")
    _check_montana_outputs(child, initial)
    child.set_input("taxable_interest_income", 2024, [400])

    # Line 11 = min(1,000, 400 + 0) = 400, even before setting zero dividends.
    # 50,400 - 14,600 - 400 = 35,400. Tax = 35,400 x 5.9% - 246 = 1,842.60.
    capped = (400, 35_400, 1_842.60)
    _check_montana_outputs(child, capped)
    child.set_input("dividend_income", 2024, [0])
    _check_montana_outputs(child, capped)
    _check_montana_outputs(parent, initial)
    _check_montana_outputs(sibling, initial)
