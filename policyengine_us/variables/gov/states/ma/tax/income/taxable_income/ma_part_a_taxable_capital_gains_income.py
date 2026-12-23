from policyengine_us.model_api import *


class ma_part_a_taxable_capital_gains_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A taxable capital gains at the short-term rate"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/doc/2025-form-1-instructions/download#page=27"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        part_a_agi = tax_unit("ma_part_a_agi", period)
        # Schedule B, line 33: dividends after the capital losses applied.
        dividends = tax_unit("ma_part_a_adjusted_dividends", period)
        cg_agi = part_a_agi - dividends
        div_excess_exemption = tax_unit("ma_part_a_div_excess_exemption", period)
        taxable_collectibles = tax_unit("ma_part_a_taxable_collectible_gains", period)
        collectibles = tax_unit("ma_long_term_collectible_gains_after_losses", period)
        excess_exemption = where(
            collectibles > 0,
            tax_unit("ma_part_b_excess_exemption", period),
            div_excess_exemption,
        )
        # Schedule B line 39 worksheet assigns the remaining gains to Form 1 line 23a.
        return max_(0, cg_agi - excess_exemption - taxable_collectibles)
