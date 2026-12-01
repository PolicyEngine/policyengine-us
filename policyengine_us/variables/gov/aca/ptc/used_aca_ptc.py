from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    used_coverage_month_credit,
)


class used_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Used ACA premium tax credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)"

    def formula(tax_unit, period, parameters):
        # The credit cannot exceed the enrollment premiums of the coverage
        # family (26 CFR 1.36B-3(d)(1)(i)); an enrollee outside the tax family
        # pays their own share of the policy.
        return min_(
            tax_unit("aca_ptc", period),
            tax_unit("aca_ptc_coverage_family_premium", period),
        )

    def formula_2027(tax_unit, period, parameters):
        return used_coverage_month_credit(
            tax_unit, period, parameters, used_aca_ptc.formula
        )
