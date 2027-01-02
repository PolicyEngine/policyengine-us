from policyengine_us.model_api import *


class ma_part_a_net_capital_gains(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part A net capital gains and losses before Part C offsets"
    unit = USD
    definition_period = YEAR
    reference = "https://www.mass.gov/doc/2025-schedule-b-interest-dividends-and-certain-capital-gains-and-losses/download#page=1"
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        # Schedule B line 19c nets short-term gains and losses against
        # collectibles. A tax unit dependent's are on the dependent's own return.
        return tax_unit_non_dep_add(
            tax_unit,
            period,
            ["short_term_capital_gains", "ma_long_term_collectible_gains"],
        )
