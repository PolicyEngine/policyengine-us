from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    applied_aca_ptc_by_month,
    uses_coverage_month_credit,
)


class assigned_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned ACA premium tax credit for tax unit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/36B"

    def formula(tax_unit, period, parameters):
        return tax_unit("aca_ptc", period) * tax_unit(
            "takes_up_aca_if_eligible", period
        )

    def formula_2027(tax_unit, period, parameters):
        use_monthly = uses_coverage_month_credit(tax_unit, period, parameters)
        annual_credit = tax_unit("aca_ptc", period)
        if use_monthly.any():
            applied = applied_aca_ptc_by_month(tax_unit, period).sum(axis=0)
            annual_credit = where(use_monthly, applied, annual_credit)
        return annual_credit * tax_unit("takes_up_aca_if_eligible", period)
