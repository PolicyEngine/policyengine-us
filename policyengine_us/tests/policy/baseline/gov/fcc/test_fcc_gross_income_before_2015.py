import pytest

from policyengine_core.errors import ParameterNotFoundError

from policyengine_us import Simulation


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
