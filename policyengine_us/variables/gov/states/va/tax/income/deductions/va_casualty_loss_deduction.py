from policyengine_us.model_api import *


class va_casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized casualty and theft loss deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Conformity Worksheet: recompute Schedule A line 15 with conformity FAGI.
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2024/schedule-2024.pdf#page=2",
        "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2",
        # 2025 Schedule A instructions, Conformity, PDF page 1.
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        return tax_unit("casualty_loss_deduction", period)

    def formula_2024(tax_unit, period, parameters):
        # Schedule A line 15 is Form 4684 line 18, which subtracts a share of
        # federal AGI. The Conformity Worksheet substitutes conformity FAGI.
        # A positive federal deduction implies the losses above the federal
        # floor; the model allows no casualty losses without one.
        floor = parameters(period).gov.irs.deductions.itemized.casualty.floor
        federal_deduction = tax_unit("casualty_loss_deduction", period)
        federal_agi = tax_unit("positive_agi", period)
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        losses = federal_deduction + floor * federal_agi
        return where(federal_deduction > 0, max_(losses - floor * conformity_agi, 0), 0)
