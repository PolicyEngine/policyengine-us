from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class va_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized deduction for gifts to charity"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2"

    def formula(tax_unit, period, parameters):
        federal_deduction = tax_unit("charitable_deduction", period)
        federal_agi = tax_unit("positive_agi", period)
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        federal_calculated = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, federal_agi
        )
        va_calculated = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, conformity_agi
        )
        # Adjust the modeled gifts while preserving any separately filed amount.
        return max_(federal_deduction + (va_calculated - federal_calculated), 0)
