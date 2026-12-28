from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    uses_coverage_month_credit,
)


class assigned_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned ACA premium tax credit for tax unit"
    documentation = (
        "The available ACA premium tax credit (aca_ptc) for a tax unit that "
        "takes up subsidized Marketplace coverage (effective_takes_up_aca), "
        "and zero otherwise. This is the amount before the cap at the coverage "
        "family's selected-plan premium applied by used_aca_ptc, except in "
        "California from 2027, where both use the applied monthly credit."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        return tax_unit("aca_ptc", period) * tax_unit("effective_takes_up_aca", period)

    def formula_2027(tax_unit, period, parameters):
        use_monthly = uses_coverage_month_credit(tax_unit, period)
        annual_credit = tax_unit("aca_ptc", period)
        if use_monthly.any():
            applied = tax_unit("used_aca_ptc", period)
            annual_credit = where(use_monthly, applied, annual_credit)
        return annual_credit * tax_unit("effective_takes_up_aca", period)
