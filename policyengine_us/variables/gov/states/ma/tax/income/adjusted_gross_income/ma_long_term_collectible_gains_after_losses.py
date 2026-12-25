from policyengine_us.model_api import *


class ma_long_term_collectible_gains_after_losses(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA long-term gains on collectibles after capital loss offsets"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/doc/2025-form-1-instructions/download#page=26"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        collectibles = tax_unit("ma_long_term_collectible_gains", period)
        part_a_net_gain = tax_unit("ma_part_a_net_capital_gains", period)
        part_c_net_gain = tax_unit("ma_long_term_capital_gains", period)
        # Schedule B line 27 and M.G.L. c. 62, § 2(c)(3). Losses offset
        # short-term gains before reducing the deductible collectible gain.
        gain_after_losses = max_(0, part_a_net_gain + min_(0, part_c_net_gain))
        return min_(collectibles, gain_after_losses)
