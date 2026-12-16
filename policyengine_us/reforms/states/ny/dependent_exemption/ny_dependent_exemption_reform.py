from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.ny_exemptions import (
    ny_dependent_exemption_count,
)


def create_ny_dependent_exemption() -> Reform:
    class ny_exemptions(Variable):
        value_type = float
        entity = TaxUnit
        label = "NY exemptions"
        unit = USD
        definition_period = YEAR
        reference = "https://www.nysenate.gov/legislation/laws/TAX/616"
        defined_for = StateCode.NY

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ny.dependent_exemption
            age_limit = p.age_limit.threshold if p.age_limit.in_effect else None
            count = ny_dependent_exemption_count(tax_unit, period, age_limit)
            return count * p.amount

    class reform(Reform):
        def apply(self):
            self.update_variable(ny_exemptions)

    return reform


def create_ny_dependent_exemption_reform_fn(parameters, period, bypass: bool = False):
    if bypass:
        return create_ny_dependent_exemption()

    p = parameters.gov.contrib.states.ny.dependent_exemption

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ny_dependent_exemption()
    else:
        return None


ny_dependent_exemption_reform = create_ny_dependent_exemption_reform_fn(
    None, None, bypass=True
)
