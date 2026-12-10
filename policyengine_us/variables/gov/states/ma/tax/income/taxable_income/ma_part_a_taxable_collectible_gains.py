from policyengine_us.model_api import *


class ma_part_a_taxable_collectible_gains(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A taxable long-term gains on collectibles"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/doc/2025-form-1-instructions/download#page=27"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        collectibles = tax_unit("ma_long_term_collectible_gains_after_losses", period)
        deduction = tax_unit("ma_long_term_collectibles_deduction", period)
        excess_exemption = tax_unit("ma_part_b_excess_exemption", period)
        # Schedule B line 39 worksheet applies the excess exemption to
        # the post-deduction collectible gain first.
        return max_(0, collectibles - deduction - excess_exemption)
