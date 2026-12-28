import pytest

from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system


def test_calculated_gross_income_does_not_replace_a_dependents_income():
    """Before 2015 only an entered irs_gross_income can count alone."""
    # The teenager's taxable Social Security isn't entered, and it needs a limit
    # that the model has only from 2015.
    parts = {"taxable_unemployment_compensation": 0, "taxable_social_security": 0}
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": 40, "employment_income": 16_140, **parts},
                "child": {
                    "age": 16,
                    "is_tax_unit_dependent": True,
                    "employment_income": 5_400,
                    **parts,
                },
            },
            "households": {
                "home": {"members": ["parent", "child"], "state_code": "FL"}
            },
        },
        default_input_period=2014,
    )

    # The calculated amount leaves out the teenager's 5,400.
    assert simulation.calculate("irs_gross_income", 2014).tolist() == [16_140, 0]
    with pytest.raises(ParameterNotFoundError):
        simulation.calculate("fcc_gross_income_person", 2014)


def test_a_dependents_social_security_counts_while_the_list_names_it():
    sources = list(system.parameters("2025-01-01").gov.irs.gross_income.sources)
    without = [name for name in sources if name != "taxable_social_security"]
    assert len(without) == len(sources) - 1
    reform = Reform.from_dict(
        {"gov.irs.gross_income.sources": {"2025-01-01.2025-12-31": without}},
        country_id="us",
    )
    situation = {
        "people": {
            "parent": {"age": 45, "employment_income": 25_000},
            "child": {
                "age": 17,
                "taxable_interest_income": 24_000,
                "social_security": 12_000,
            },
        },
        "households": {"home": {"members": ["parent", "child"], "state_code": "NV"}},
    }

    def income(**change):
        simulation = Simulation(
            situation=situation, default_input_period=2025, **change
        )
        return simulation.calculate("fcc_gross_income_person", 2025).tolist()

    # IRC 86 includes half of (24,000 + 6,000 - 25,000) = 2,500.
    assert income() == [25_000, 26_500]
    assert income(reform=reform) == [25_000, 24_000]
