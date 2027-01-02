from policyengine_us.model_api import *


class sc_net_operating_loss_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "South Carolina federal net operating loss addition"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.SC
    reference = "https://dor.sc.gov/sites/dor/files/forms/SC1040Instr_2025.pdf#page=5"

    def formula(tax_unit, period, parameters):
        deduction = tax_unit("net_operating_loss_deduction", period)
        p = parameters(period).gov.states.sc.tax.income.deductions.sciad
        if p.in_effect or not deduction.any():
            return deduction
        # Only restore what was deducted above the federal taxable income floor.
        signed = (
            tax_unit("adjusted_gross_income", period)
            - tax_unit("exemptions", period)
            - tax_unit("taxable_income_deductions", period)
        )
        return max_(0, signed + deduction) - max_(0, signed)
