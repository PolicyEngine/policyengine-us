"""How the US system's parameters are built, and what a reform changes in them.

The law's parameters are built once, by policyengine-core's sequence of steps
with this package's own steps in it (``CountryTaxBenefitSystem.parameter_steps``).
A reform then applies once, and every parameter that grows from an amount it
changed grows again.
"""

import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import CountryTaxBenefitSystem, system

SINGLE_STANDARD_DEDUCTION = "gov.irs.deductions.standard.amount.SINGLE"
# A year whose amount the parameter file states.
DOUBLED_YEAR = 2027


class DoublesTheStandardDeduction(Reform):
    """A reform whose result shows how many times it was applied."""

    def apply(self):
        self.modify_parameters(double_the_standard_deduction)


def double_the_standard_deduction(parameters):
    deduction = parameters.get_child(SINGLE_STANDARD_DEDUCTION)
    deduction.update(
        period=f"year:{DOUBLED_YEAR}:1",
        value=2 * deduction(f"{DOUBLED_YEAR}-01-01"),
    )
    return parameters


def value(policy, path, year):
    return policy.parameters.get_child(path)(f"{year}-01-01")


@pytest.mark.parametrize(
    "build",
    [
        lambda: CountryTaxBenefitSystem(reform=DoublesTheStandardDeduction),
        lambda: system.derive_reform_system(DoublesTheStandardDeduction),
        lambda: (
            Simulation(
                situation={"people": {"person": {"age": {DOUBLED_YEAR: 40}}}},
                reform=DoublesTheStandardDeduction,
            ).tax_benefit_system
        ),
    ],
    ids=["constructor", "derived", "simulation"],
)
def test_reform_that_doubles_a_value_applies_once(build):
    law_value = value(system, SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR)
    assert value(build(), SINGLE_STANDARD_DEDUCTION, DOUBLED_YEAR) == 2 * law_value
