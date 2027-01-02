import numpy as np

from policyengine_us import Simulation
from policyengine_us.model_api import YEAR, Reform, TaxUnit, Variable


class tax_unit_social_security(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(12_500)


class SocialSecurityTotalReform(Reform):
    def apply(self):
        self.update_variable(tax_unit_social_security)


def test_social_security_overrides_invalidate_cached_branch_values():
    year = 2025
    sim = Simulation(
        situation={
            "people": {
                "filer": {"social_security_retirement": {year: 2_000}},
                "child": {
                    "age": {year: 10},
                    "is_tax_unit_dependent": {year: True},
                    "social_security_survivors": {year: 8_000},
                },
            },
            "tax_units": {"return": {"members": ["filer", "child"]}},
        }
    )
    base = "tax_unit_social_security_for_taxability"
    exempt = "filer_tax_exempt_social_security"
    np.testing.assert_equal(sim.calculate(base, year), [2_000])
    np.testing.assert_equal(sim.calculate(exempt, year), [2_000])

    branch = sim.get_branch("reported")
    branch.set_input("tax_unit_social_security", year, [12_500])
    branch.set_input("tax_exempt_social_security", year, [11_000])
    child = branch.get_branch("child")
    np.testing.assert_equal(child.calculate(base, year), [4_500])
    np.testing.assert_equal(child.calculate(exempt, year), [3_000])
    np.testing.assert_equal(sim.calculate(exempt, year), [2_000])
