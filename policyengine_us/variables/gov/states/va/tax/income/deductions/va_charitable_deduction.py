from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)


class va_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized charitable deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Conformity Worksheet: recompute Schedule A line 14 with conformity FAGI.
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2024/schedule-2024.pdf#page=2",
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2",
        # 2025 Schedule A instructions, Conformity, PDF page 1.
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction", period)

    def formula_2024(tax_unit, period, parameters):
        # The Conformity Worksheet recomputes the federal percentage limits
        # with conformity FAGI in place of federal AGI.
        federal_deduction = tax_unit("charitable_deduction", period)
        federal_agi = tax_unit("positive_agi", period)
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        at_federal_agi = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, federal_agi
        )
        at_conformity_agi = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, conformity_agi
        )
        # Apply the change to the federal deduction, so a supplied federal
        # deduction without its gifts carries through unchanged.
        return max_(federal_deduction + at_conformity_agi - at_federal_agi, 0)
