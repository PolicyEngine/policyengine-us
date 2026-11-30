from policyengine_us.model_api import *


class va_casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized deduction for casualty and theft losses"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2025/schedule-2025.pdf#page=2"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.casualty
        federal_deduction = tax_unit("casualty_loss_deduction", period)
        federal_floor = p.floor * tax_unit("positive_agi", period)
        conformity_floor = p.floor * max_(tax_unit("va_conformity_agi", period), 0)

        # A positive federal line 18 reveals the loss on line 16.
        # When the general federal deduction applies, use the modeled loss
        # even if it fell below the federal floor.
        modeled_loss = p.active * add(tax_unit, period, ["casualty_loss"])
        inferred_loss = where(
            federal_deduction > 0, federal_deduction + federal_floor, modeled_loss
        )
        filed_loss = tax_unit("va_casualty_loss_before_agi_floor", period)
        loss = where(filed_loss >= 0, filed_loss, inferred_loss)
        return where(
            (filed_loss < 0) & (conformity_floor == federal_floor),
            federal_deduction,
            max_(loss - conformity_floor, 0),
        )
