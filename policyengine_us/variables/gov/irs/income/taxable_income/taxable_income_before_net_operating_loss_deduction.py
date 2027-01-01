from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.net_operating_loss_deduction import (
    without_net_operating_loss,
)


class taxable_income_before_net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal taxable income without the net operating loss deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.ny.gov/forms/html-instructions/2025/it/it225i-2025.htm"

    def formula(tax_unit, period, parameters):
        deduction = tax_unit("net_operating_loss_deduction", period)
        if not deduction.any():
            return tax_unit("taxable_income", period)
        branch = without_net_operating_loss(tax_unit, period)
        return branch.calculate("taxable_income", period)
