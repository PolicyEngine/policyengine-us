from policyengine_us.model_api import *


class ia_net_operating_loss_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa federal net operating loss addition"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/code/422.7.pdf"

    def formula(tax_unit, period, parameters):
        # Section 422.7(3) covers pre-2023 losses. The newer balance cannot
        # separate 2018-22 from later losses, so restore the entire amount
        # deducted above the federal taxable income floor for now.
        deduction = tax_unit("net_operating_loss_deduction", period)
        if not deduction.any():
            return deduction
        signed = (
            tax_unit("adjusted_gross_income", period)
            - tax_unit("exemptions", period)
            - tax_unit("taxable_income_deductions", period)
        )
        return max_(0, signed + deduction) - max_(0, signed)
